"""Independently verify exact univariate closed-interval Bernstein certificates."""
import argparse
from math import comb
from pathlib import Path
import sys

from jsonschema import Draft202012Validator, ValidationError

from axiom.bernstein_interval import INTERVAL_SCHEMA, MAX_SUBDIVISION_DEPTH, prepare, verify as produce_interval
from axiom.exact import digest, encoded
from axiom.exact_cli import load_json
from axiom.identity_certificate import IntegerBudget, Limit, expand, pair, strict_pair, wire_pair
from axiom.plan_receipt import pinned_bytes
from axiom.polynomial_identity import MAX_INPUT
from axiom.validate import SCHEMA_PATH

FORMAT="AXIOM-NONNEGATIVITY-CERTIFICATE/0.1"
RESULT_FORMAT="AXIOM-NONNEGATIVITY-CERTIFICATE-VERIFICATION/0.1"
CERT_SCHEMA=SCHEMA_PATH.with_name("polynomial-nonnegativity-certificate-0.1.schema.json")
MAX_CERTIFICATE=512*1024


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def as_pair(value):
    strict_pair(value)
    return value["num"],value["den"]


def add(a,b,budget):
    return pair(budget.add(budget.mul(a[0],b[1]),budget.mul(b[0],a[1])),
                budget.mul(a[1],b[1]),budget)


def sub(a,b,budget):
    return add(a,(-b[0],b[1]),budget)


def mul(a,b,budget):
    return pair(budget.mul(a[0],b[0]),budget.mul(a[1],b[1]),budget)


def power(a,n,budget):
    result=(1,1)
    for _ in range(n):
        result=mul(result,a,budget)
    return result


def compare(a,b,budget):
    d=budget.add(budget.mul(a[0],b[1]),-budget.mul(b[0],a[1]))
    return (d>0)-(d<0)


def direct_coefficients(polynomial,a,b,budget):
    """Integer common-denominator polynomial, direct affine transform per leaf."""
    coeff,den=polynomial
    n=max((key[0] for key in coeff),default=0)
    width=sub(b,a,budget)
    transformed=[(0,1)]*(n+1)
    for (k,),value in coeff.items():
        for j in range(k+1):
            term=mul(pair(value,den,budget),(comb(k,j),1),budget)
            term=mul(term,power(a,k-j,budget),budget)
            term=mul(term,power(width,j,budget),budget)
            transformed[j]=add(transformed[j],term,budget)
    result=[]
    for k in range(n+1):
        total=(0,1)
        for j in range(k+1):
            total=add(total,mul(transformed[j],pair(comb(k,j),comb(n,j),budget),budget),budget)
        result.append(total)
    return result


def evaluate_original(node,point,budget):
    """Independent scalar integer-pair expression evaluation at rational x."""
    op=node["op"]
    if op=="const":
        return node["value"]["num"],node["value"]["den"]
    if op=="var":
        return point
    if op=="pow":
        return power(evaluate_original(node["base"],point,budget),node["exponent"],budget)
    result=(0,1) if op=="add" else (1,1)
    for child in node["args"]:
        val=evaluate_original(child,point,budget)
        result=add(result,val,budget) if op=="add" else mul(result,val,budget)
    return result


def check_coeffs(provided,actual):
    require([as_pair(v) for v in provided]==actual,"certificate Bernstein coefficient mismatch")


def independent_verify(raw,schema,cert,cert_schema,assertion_pin,schema_pin,cert_schema_pin):
    """No producer normalization, coefficient transformation or subdivision is called."""
    require(len(raw)<=MAX_INPUT and len(schema)<=MAX_INPUT and len(cert_schema)<=MAX_INPUT,
            "independent verifier input exceeds byte limit")
    require(digest(raw)==assertion_pin and digest(schema)==schema_pin and digest(cert_schema)==cert_schema_pin,
            "independent verifier input/schema digest mismatch")
    document,a,b=prepare(raw,schema)  # shared syntax validation only
    a,b=(a.numerator,a.denominator),(b.numerator,b.denominator)
    Draft202012Validator(load_json(cert_schema)).validate(cert)
    require(cert["assertion_sha256"]==assertion_pin and cert["assertion_schema_sha256"]==schema_pin
            and cert["certificate_schema_sha256"]==cert_schema_pin and cert["claim_id"]==document["claim_id"]
            and cert["variable"]==document["variable"],
            "certificate source/claim/schema identity mismatch")
    require(as_pair(cert["interval"]["lower"])==a and as_pair(cert["interval"]["upper"])==b,
            "certificate interval differs from assertion")
    budget=IntegerBudget()
    polynomial=expand(document["polynomial"],[document["variable"]],budget)
    check_coeffs(cert["root_bernstein_coefficients"],direct_coefficients(polynomial,a,b,budget))
    if cert["status"]=="ACCEPTED":
        cursor=a
        fullwidth=sub(b,a,budget)
        for leaf in cert["leaves"]:
            lo,hi=as_pair(leaf["lower"]),as_pair(leaf["upper"])
            depth=leaf["depth"]
            require(type(depth) is int and 0<=depth<=MAX_SUBDIVISION_DEPTH,"invalid dyadic depth")
            require(lo==cursor and compare(lo,hi,budget)<0 and compare(hi,b,budget)<=0,
                    "certificate interval gap, overlap or out-of-bound leaf")
            width=mul(fullwidth,(1,2**depth),budget)
            require(sub(hi,lo,budget)==width,"certificate leaf width differs from dyadic depth")
            offset=sub(lo,a,budget)
            index=mul(offset,(width[1],width[0]),budget)
            require(index[1]==1 and 0<=index[0]<2**depth,"certificate leaf not dyadic aligned")
            actual=direct_coefficients(polynomial,lo,hi,budget)
            check_coeffs(leaf["coefficients"],actual)
            require(all(v[0]>=0 for v in actual),"certificate leaf is not Bernstein nonnegative")
            cursor=hi
        require(cursor==b,"certificate leaves do not cover whole interval")
        require(cert["counterexample"] is None,"accepted proof has counterexample")
    else:
        witness=cert["counterexample"]
        require(set(witness["assignment"])=={document["variable"]},"witness variable identity mismatch")
        point=as_pair(witness["assignment"][document["variable"]])
        require(compare(a,point,budget)<=0 and compare(point,b,budget)<=0,"witness is outside declared interval")
        actual=evaluate_original(document["polynomial"],point,budget)
        require(actual[0]<0 and actual==as_pair(witness["value"]),
                "witness does not independently refute nonnegativity")
        require(cert["leaves"] is None,"rejected certificate cannot include proof partition")
    return cert["status"],budget.ops



def certificate_verification_report(raw,schema,cert_raw,cert_schema,assertion_pin,schema_pin,cert_schema_pin,cert_pin):
    """Produce canonical report only from independently verified interval evidence."""
    require(0<len(cert_raw)<=MAX_CERTIFICATE and digest(cert_raw)==cert_pin,
            "certificate size or independent digest differs")
    cert=load_json(cert_raw)
    require(encoded(cert)+b"\n"==cert_raw,"expected canonical certificate bytes")
    status,operations=independent_verify(raw,schema,cert,cert_schema,assertion_pin,schema_pin,cert_schema_pin)
    return {"format":RESULT_FORMAT,"status":"CERTIFICATE_VALID","verified_outcome":status,
            "certificate_sha256":cert_pin,"assertion_sha256":assertion_pin,
            "assertion_schema_sha256":schema_pin,"certificate_schema_sha256":cert_schema_pin,
            "independent_integer_operations":operations,"nonnegativity_established":status=="ACCEPTED",
            "canonical_promotion_authorized":False,"scientific_truth_established":False,"producer_authenticated":False}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    methods=parser.add_subparsers(dest="command",required=True)
    for name in ("create","verify"):
        sub=methods.add_parser(name);sub.add_argument("assertion",type=Path)
        sub.add_argument("--input-sha256",required=True);sub.add_argument("--schema-sha256",required=True)
        sub.add_argument("--certificate-schema-sha256",required=True)
        if name=="create":sub.add_argument("--expect-status",required=True,choices=("ACCEPTED","REJECTED","INCONCLUSIVE"))
        else:
            sub.add_argument("--certificate",type=Path,required=True);sub.add_argument("--certificate-sha256",required=True)
    args=parser.parse_args(argv)
    try:
        raw=pinned_bytes(args.assertion,args.input_sha256,MAX_INPUT)
        schema=pinned_bytes(INTERVAL_SCHEMA,args.schema_sha256,MAX_INPUT)
        cert_schema=pinned_bytes(CERT_SCHEMA,args.certificate_schema_sha256,MAX_INPUT)
        if args.command=="create":
            result=produce_interval(raw,schema)
            require(result["status"]==args.expect_status,"actual interval outcome differs from independent expectation")
            if result["status"]=="INCONCLUSIVE":
                output={"format":RESULT_FORMAT,"status":"INCONCLUSIVE","certificate_issued":False,
                        "resource_limit":result["resource_limit"],"assertion_sha256":args.input_sha256,
                        "nonnegativity_established":False,"canonical_promotion_authorized":False}
                code=1
            else:
                output={k:result[k] for k in ("claim_id","variable","interval","status","root_bernstein_coefficients",
                                              "counterexample")}
                output["leaves"]=None if result["leaves"] is None else [
                    {k:v for k,v in leaf.items() if k!="status"} for leaf in result["leaves"]]
                output.update(format=FORMAT,assertion_sha256=args.input_sha256,assertion_schema_sha256=args.schema_sha256,
                              certificate_schema_sha256=args.certificate_schema_sha256)
                try:
                    independent_verify(raw,schema,output,cert_schema,args.input_sha256,args.schema_sha256,args.certificate_schema_sha256)
                    if len(encoded(output))+1>MAX_CERTIFICATE:raise Limit("certificate output size limit")
                    code=0
                except Limit as exc:
                    output={"format":RESULT_FORMAT,"status":"INCONCLUSIVE","certificate_issued":False,
                            "resource_limit":str(exc),"assertion_sha256":args.input_sha256,
                            "nonnegativity_established":False,"canonical_promotion_authorized":False}
                    code=1
        else:
            cert_raw=pinned_bytes(args.certificate,args.certificate_sha256,MAX_CERTIFICATE)
            output=certificate_verification_report(raw,schema,cert_raw,cert_schema,args.input_sha256,
                                                   args.schema_sha256,args.certificate_schema_sha256,args.certificate_sha256)
            code=0
        data=encoded(output)+b"\n"
    except ValidationError:
        parser.error("interval or certificate schema validation failed")
    except (OSError,ValueError,TypeError,KeyError,RecursionError) as exc:
        parser.error(f"nonnegativity certificate failed: {exc}")
    sys.stdout.buffer.write(data)
    return code


if __name__=="__main__":
    raise SystemExit(main())
