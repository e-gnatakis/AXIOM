"""Portable exact symbolic identity evidence with an independent integer verifier."""
import argparse
from math import gcd
from pathlib import Path
import sys

from jsonschema import Draft202012Validator, ValidationError

from axiom.exact import digest, encoded
from axiom.exact_cli import load_json
from axiom.plan_receipt import pinned_bytes
from axiom.polynomial_identity import (
    IDENTITY_SCHEMA, MAX_INPUT, MAX_BITS, MAX_DEGREE, MAX_OPERATIONS, MAX_TERMS,
    validate_ast, verify as produce_identity_result,
)

CERT_SCHEMA = IDENTITY_SCHEMA.with_name("polynomial-identity-certificate-0.1.schema.json")
FORMAT = "AXIOM-POLYNOMIAL-IDENTITY-CERTIFICATE/0.1"
RESULT_FORMAT = "AXIOM-POLYNOMIAL-IDENTITY-CERTIFICATE-VERIFICATION/0.1"
MAX_CERTIFICATE = 512 * 1024
MAX_TEMP_BITS = 2*MAX_BITS+1


class Limit(ValueError):
    """Independent verifier cannot complete within its conservative bounds."""


class IntegerBudget:
    """Independent integer arithmetic budget; no Fraction-based normalizer."""
    def __init__(self):
        self.ops=0

    def tick(self):
        if self.ops>=MAX_OPERATIONS:
            raise Limit("integer verifier operation limit")
        self.ops+=1

    def bound(self,value,limit=MAX_BITS):
        if abs(value).bit_length()>limit:
            raise Limit("integer verifier bit limit")
        return value

    def mul(self,a,b):
        self.tick()
        if a and b and abs(a).bit_length()+abs(b).bit_length()-1>MAX_TEMP_BITS:
            raise Limit("integer verifier product bit limit")
        return self.bound(a*b,MAX_TEMP_BITS)

    def add(self,a,b):
        self.tick()
        return self.bound(a+b,MAX_TEMP_BITS)

    def factor_gcd(self,a,b):
        self.tick()
        return gcd(a,b)


def clean(coeff,den,budget):
    """A sparse integer polynomial divided by one positive common denominator."""
    if den<=0:
        raise ValueError("invalid common denominator")
    if not coeff:
        return {},1
    common=den
    for value in coeff.values():
        common=budget.factor_gcd(common,abs(value))
    budget.bound(den//common)
    return {k:budget.bound(v//common) for k,v in coeff.items()},den//common


def insert(out,key,value,budget):
    if not value:
        return
    if sum(key)>MAX_DEGREE:
        raise Limit("integer verifier degree limit")
    total=budget.add(out.get(key,0),value)
    if total:
        if key not in out and len(out)>=MAX_TERMS:
            raise Limit("integer verifier term limit")
        out[key]=total
    else:
        out.pop(key,None)


def add_polys(a,b,budget,sign=1):
    ac,ad=a;bc,bd=b
    common=budget.factor_gcd(ad,bd)
    sa,sb=bd//common,ad//common
    den=budget.mul(ad,sa)
    out={}
    for k,v in ac.items():
        insert(out,k,budget.mul(v,sa),budget)
    for k,v in bc.items():
        insert(out,k,budget.mul(sign*v,sb),budget)
    return clean(out,den,budget)


def mul_polys(a,b,budget):
    ac,ad=a;bc,bd=b
    if not ac or not bc:
        return {},1
    den=budget.mul(ad,bd)
    out={}
    for ak,av in ac.items():
        for bk,bv in bc.items():
            key=tuple(x+y for x,y in zip(ak,bk))
            if sum(key)>MAX_DEGREE:
                raise Limit("integer verifier degree limit")
            insert(out,key,budget.mul(av,bv),budget)
    return clean(out,den,budget)


def expand(node,names,budget):
    """Independent recursion over integer maps with shared denominators."""
    zero=(0,)*len(names)
    one=({zero:1},1)
    op=node["op"]
    if op=="const":
        n,d=node["value"]["num"],node["value"]["den"]
        return ({zero:n},d) if n else ({},1)
    if op=="var":
        return {tuple(int(n==node["name"]) for n in names):1},1
    if op=="pow":
        base=expand(node["base"],names,budget)
        result=one
        for _ in range(node["exponent"]):
            result=mul_polys(result,base,budget)
        return result
    result=({},1) if op=="add" else one
    for child in node["args"]:
        actual=expand(child,names,budget)
        result=add_polys(result,actual,budget) if op=="add" else mul_polys(result,actual,budget)
    return result


def pair(n,d,budget):
    common=budget.factor_gcd(abs(n),d)
    return budget.bound(n//common),budget.bound(d//common)


def wire_pair(value):
    return {"num":value[0],"den":value[1]}


def canonical_terms(poly,names,budget):
    coeff,den=poly
    return [{"powers":{n:e for n,e in zip(names,key) if e},
             "coefficient":wire_pair(pair(value,den,budget))}
            for key,value in sorted(coeff.items())]


def evaluate(node,assignment,budget):
    """Original expression evaluation with scalar integer numerator/denominator pairs."""
    op=node["op"]
    if op=="const":
        return node["value"]["num"],node["value"]["den"]
    if op=="var":
        return assignment[node["name"]],1
    if op=="pow":
        base= evaluate(node["base"],assignment,budget)
        out=(1,1)
        for _ in range(node["exponent"]):
            out=pair(budget.mul(out[0],base[0]),budget.mul(out[1],base[1]),budget)
        return out
    out=(0,1) if op=="add" else (1,1)
    for child in node["args"]:
        n,d=evaluate(child,assignment,budget)
        if op=="add":
            out=pair(budget.add(budget.mul(out[0],d),budget.mul(n,out[1])),budget.mul(out[1],d),budget)
        else:
            out=pair(budget.mul(out[0],n),budget.mul(out[1],d),budget)
    return out


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def strict_pair(value):
    require(type(value["num"]) is int and type(value["den"]) is int and value["den"]>0
            and abs(value["num"]).bit_length()<=MAX_BITS and value["den"].bit_length()<=MAX_BITS
            and gcd(abs(value["num"]),value["den"])==1,"invalid exact bounded certificate rational")


def check_certificate_shape(cert,schema):
    Draft202012Validator(load_json(schema)).validate(cert)
    for label in ("left_terms","right_terms","difference_terms"):
        for term in cert[label]:
            strict_pair(term["coefficient"])
            require(all(type(v) is int for v in term["powers"].values()),"invalid exact exponent")
    if cert["counterexample"] is not None:
        w=cert["counterexample"]
        for val in [*w["assignment"].values(),w["left"],w["right"]]:
            strict_pair(val)


def independent_verify(raw,source_schema,cert,cert_schema,assertion_pin,source_schema_pin,cert_schema_pin):
    """Re-establish exact algebraic evidence without the producer normalizer."""
    require(len(raw)<=MAX_INPUT and len(source_schema)<=MAX_INPUT and len(cert_schema)<=MAX_INPUT,
            "independent verifier input exceeds byte limit")
    require(digest(raw)==assertion_pin and digest(source_schema)==source_schema_pin
            and digest(cert_schema)==cert_schema_pin,"independent verifier raw input/schema digest mismatch")
    document=load_json(raw)
    names=validate_ast(document,load_json(source_schema))
    check_certificate_shape(cert,cert_schema)
    require(cert["assertion_sha256"]==assertion_pin and cert["assertion_schema_sha256"]==source_schema_pin
            and cert["certificate_schema_sha256"]==cert_schema_pin and cert["claim_id"]==document["claim_id"]
            and cert["variables"]==names,"certificate assertion/schema/claim identity mismatch")
    budget=IntegerBudget()
    l,r=expand(document["left"],names,budget),expand(document["right"],names,budget)
    diff=add_polys(l,r,budget,-1)
    for name,value in (("left_terms",l),("right_terms",r),("difference_terms",diff)):
        require(cert[name]==canonical_terms(value,names,budget),"certificate coefficient map differs from independent expansion")
    actual="REJECTED" if diff[0] else "ACCEPTED"
    require(cert["status"]==actual,"certificate status disagrees with independent coefficients")
    if actual=="REJECTED":
        w=cert["counterexample"]
        require(isinstance(w,dict) and set(w["assignment"])==set(names),"missing or wrong witness variables")
        assignment={}
        for name,val in w["assignment"].items():
            require(val["den"]==1 and -MAX_DEGREE<=val["num"]<=MAX_DEGREE,"witness exceeds bounded integer domain")
            assignment[name]=val["num"]
        lhs,rhs=evaluate(document["left"],assignment,budget),evaluate(document["right"],assignment,budget)
        require(lhs!=rhs and w["left"]==wire_pair(lhs) and w["right"]==wire_pair(rhs),
                "certificate witness does not independently refute identity")
    else:
        require(cert["counterexample"] is None,"accepted identity cannot carry counterexample")
    return actual,budget.ops



def certificate_verification_report(raw,schema,cert_raw,cert_schema,assertion_pin,schema_pin,cert_schema_pin,cert_pin):
    """Produce canonical report only from a freshly independently verified certificate."""
    require(0<len(cert_raw)<=MAX_CERTIFICATE and digest(cert_raw)==cert_pin,
            "certificate size or independent digest differs")
    cert=load_json(cert_raw)
    require(encoded(cert)+b"\n"==cert_raw,"expected canonical certificate bytes")
    status,operations=independent_verify(raw,schema,cert,cert_schema,assertion_pin,schema_pin,cert_schema_pin)
    return {"format":RESULT_FORMAT,"status":"CERTIFICATE_VALID","verified_outcome":status,
            "certificate_sha256":cert_pin,"assertion_sha256":assertion_pin,
            "assertion_schema_sha256":schema_pin,"certificate_schema_sha256":cert_schema_pin,
            "independent_integer_operations":operations,"polynomial_identity_established":status=="ACCEPTED",
            "canonical_promotion_authorized":False,"scientific_truth_established":False,"producer_authenticated":False}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest="command",required=True)
    for name in ("create","verify"):
        cli=commands.add_parser(name)
        cli.add_argument("assertion",type=Path)
        cli.add_argument("--input-sha256",required=True)
        cli.add_argument("--schema-sha256",required=True)
        cli.add_argument("--certificate-schema-sha256",required=True)
        if name=="create":
            cli.add_argument("--expect-status",required=True,choices=("ACCEPTED","REJECTED","INCONCLUSIVE"))
        else:
            cli.add_argument("--certificate",type=Path,required=True)
            cli.add_argument("--certificate-sha256",required=True)
    args=parser.parse_args(argv)
    try:
        raw=pinned_bytes(args.assertion,args.input_sha256,MAX_INPUT)
        schema=pinned_bytes(IDENTITY_SCHEMA,args.schema_sha256,MAX_INPUT)
        cert_schema=pinned_bytes(CERT_SCHEMA,args.certificate_schema_sha256,MAX_INPUT)
        if args.command=="create":
            # The producer may use the existing independent Fraction checker;
            # verify never calls it.
            result=produce_identity_result(raw,schema)
            require(result["status"]==args.expect_status,"actual outcome differs from independent expectation")
            if result["status"]=="INCONCLUSIVE":
                output={"format":RESULT_FORMAT,"status":"INCONCLUSIVE","certificate_issued":False,
                        "resource_limit":result["resource_limit"],"assertion_sha256":args.input_sha256,
                        "polynomial_identity_established":False,"canonical_promotion_authorized":False}
                code=1
            else:
                output={k:result[k] for k in ("claim_id","variables","status","left_terms","right_terms","difference_terms","counterexample")}
                output.update(format=FORMAT,assertion_sha256=args.input_sha256,assertion_schema_sha256=args.schema_sha256,
                              certificate_schema_sha256=args.certificate_schema_sha256)
                # Refuse to issue a certificate that cannot be independently checked.
                try:
                    independent_verify(raw,schema,output,cert_schema,args.input_sha256,args.schema_sha256,args.certificate_schema_sha256)
                    if len(encoded(output))+1>MAX_CERTIFICATE:
                        raise Limit("certificate output size limit")
                    code=0
                except Limit as exc:
                    output={"format":RESULT_FORMAT,"status":"INCONCLUSIVE","certificate_issued":False,
                            "resource_limit":str(exc),"assertion_sha256":args.input_sha256,
                            "polynomial_identity_established":False,"canonical_promotion_authorized":False}
                    code=1
        else:
            cert_raw=pinned_bytes(args.certificate,args.certificate_sha256,MAX_CERTIFICATE)
            output=certificate_verification_report(raw,schema,cert_raw,cert_schema,args.input_sha256,
                                                   args.schema_sha256,args.certificate_schema_sha256,args.certificate_sha256)
            code=0
        raw_output=encoded(output)+b"\n"
        if len(raw_output)>MAX_CERTIFICATE:
            raise Limit("certificate output size limit")
    except ValidationError:
        parser.error("identity or certificate schema validation failed")
    except (OSError,ValueError,TypeError,KeyError,RecursionError) as exc:
        parser.error(f"identity certificate failed: {exc}")
    sys.stdout.buffer.write(raw_output)
    return code


if __name__=="__main__":
    raise SystemExit(main())
