"""Independently verify exact bivariate Bernstein box certificates."""
import argparse
from math import comb
from pathlib import Path
import re
import sys

from jsonschema import Draft202012Validator,ValidationError

from axiom.bernstein_box import BOX_SCHEMA,MAX_DEPTH,MAX_LEAVES,prepare,verify as produce_box
from axiom.bernstein_certificate import add,sub,mul,power,compare,as_pair,require
from axiom.exact import digest,encoded
from axiom.exact_cli import load_json
from axiom.identity_certificate import IntegerBudget,Limit,expand,pair
from axiom.plan_receipt import pinned_bytes
from axiom.polynomial_identity import MAX_INPUT,MAX_DEGREE
from axiom.validate import SCHEMA_PATH

FORMAT="AXIOM-BIVARIATE-NONNEGATIVITY-CERTIFICATE/0.1"
RESULT_FORMAT="AXIOM-BIVARIATE-NONNEGATIVITY-CERTIFICATE-VERIFICATION/0.1"
CERT_SCHEMA=SCHEMA_PATH.with_name("bivariate-nonnegativity-certificate-0.1.schema.json")
MAX_CERTIFICATE=512*1024


def monomial_basis(exponent,degree,a,b,budget):
    """Direct Bernstein coefficients of x^exponent on [a,b]."""
    width=sub(b,a,budget)
    result=[]
    for k in range(degree+1):
        total=(0,1)
        for i in range(min(exponent,k)+1):
            v=mul((comb(exponent,i),1),power(a,exponent-i,budget),budget)
            v=mul(v,power(width,i,budget),budget)
            v=mul(v,pair(comb(k,i),comb(degree,i),budget),budget)
            total=add(total,v,budget)
        result.append(total)
    return result


def direct_tensor(polynomial,box,budget):
    """Direct sum of each original monomial's tensor basis contribution.

    Unlike the producer, this builds no transformed power matrix and
    does not perform separable matrix conversion or de Casteljau traversal.
    """
    coeff,den=polynomial
    nx=max((key[0] for key in coeff),default=0)
    ny=max((key[1] for key in coeff),default=0)
    require(nx<=MAX_DEGREE and ny<=MAX_DEGREE,"independent tensor dimension bound exceeded")
    (a,b),(c,d)=box
    bx={i:monomial_basis(i,nx,a,b,budget) for i in sorted({k[0] for k in coeff})}
    by={j:monomial_basis(j,ny,c,d,budget) for j in sorted({k[1] for k in coeff})}
    result=[[(0,1) for _ in range(ny+1)] for _ in range(nx+1)]
    for (i,j),integer in coeff.items():
        value=pair(integer,den,budget)
        for k in range(nx+1):
            for l in range(ny+1):
                contribution=mul(mul(value,bx[i][k],budget),by[j][l],budget)
                result[k][l]=add(result[k][l],contribution,budget)
    return result


def evaluate_original(node,point,budget):
    """Original bivariate AST evaluated via reduced integer pairs."""
    op=node["op"]
    if op=="const":
        return node["value"]["num"],node["value"]["den"]
    if op=="var":
        return point[node["name"]]
    if op=="pow":
        return power(evaluate_original(node["base"],point,budget),node["exponent"],budget)
    value=(0,1) if op=="add" else (1,1)
    for child in node["args"]:
        actual=evaluate_original(child,point,budget)
        value=add(value,actual,budget) if op=="add" else mul(value,actual,budget)
    return value


def check_coeffs(provided,actual):
    require([[as_pair(x) for x in row] for row in provided]==actual,"certificate tensor coefficient mismatch")


def read_box(value):
    return tuple((as_pair(z["lower"]),as_pair(z["upper"])) for z in value)


def reconstruct_box(root,path,budget):
    """Compute each axis independently from its path bits (no split traversal)."""
    out=[]
    for axis,(a,b) in enumerate(root):
        bits=path[axis::2]
        index=int(bits,2) if bits else 0
        width=mul(sub(b,a,budget),(1,2**len(bits)),budget)
        lo=add(a,mul(width,(index,1),budget),budget)
        hi=add(a,mul(width,(index+1,1),budget),budget)
        require(compare(lo,hi,budget)<0,"invalid reconstructed dyadic box")
        out.append((lo,hi))
    return tuple(out)


def validate_partition(leaves):
    """A complete prefix code, not area-only coverage or producer split checking."""
    paths=[l["path"] for l in leaves]
    require(1<=len(paths)<=MAX_LEAVES and len(set(paths))==len(paths) and paths==sorted(paths),
            "invalid duplicate/excessive/unordered proof leaves")
    require(all(re.fullmatch(r"[01]{0,8}",p) is not None and len(p)<=MAX_DEPTH for p in paths),
            "invalid binary path or depth")
    tips=set(paths)
    prefixes={path[:i] for path in paths for i in range(len(path))}
    require(not (tips & prefixes),"certificate leaf is ancestor of another leaf")
    nodes=tips|prefixes
    require("" in nodes and all(p+"0" in nodes and p+"1" in nodes for p in prefixes),
            "certificate partition missing binary child")


def independent_verify(raw,schema,cert,cert_schema,assertion_pin,schema_pin,cert_schema_pin):
    """Independent integer tensor verification; no producer normalization or split."""
    require(len(raw)<=MAX_INPUT and len(schema)<=MAX_INPUT and len(cert_schema)<=MAX_INPUT,
            "independent verifier input exceeds byte limit")
    require(digest(raw)==assertion_pin and digest(schema)==schema_pin and digest(cert_schema)==cert_schema_pin,
            "independent verifier input/schema digest mismatch")
    document,root=prepare(raw,schema)  # shared syntax validator only
    root=tuple(((a.numerator,a.denominator),(b.numerator,b.denominator)) for a,b in root)
    Draft202012Validator(load_json(cert_schema)).validate(cert)
    require(cert["assertion_sha256"]==assertion_pin and cert["assertion_schema_sha256"]==schema_pin
            and cert["certificate_schema_sha256"]==cert_schema_pin and cert["claim_id"]==document["claim_id"]
            and cert["variables"]==document["variables"],"certificate source/claim/schema identity mismatch")
    require(read_box(cert["box"])==root,"certificate root box differs from assertion")
    budget=IntegerBudget()
    polynomial=expand(document["polynomial"],document["variables"],budget)
    check_coeffs(cert["root_tensor_coefficients"],direct_tensor(polynomial,root,budget))
    if cert["status"]=="ACCEPTED":
        leaves=cert["leaves"];validate_partition(leaves)
        for leaf in leaves:
            box=reconstruct_box(root,leaf["path"],budget)
            require(read_box(leaf["box"])==box,"certificate dyadic leaf box or axis mismatch")
            actual=direct_tensor(polynomial,box,budget)
            check_coeffs(leaf["coefficients"],actual)
            require(all(v[0]>=0 for row in actual for v in row),"certificate leaf tensor not nonnegative")
        require(cert["counterexample"] is None,"accepted proof has counterexample")
    else:
        witness=cert["counterexample"]
        require(set(witness["assignment"])==set(document["variables"]),"wrong witness variable identity")
        point={n:as_pair(witness["assignment"][n]) for n in document["variables"]}
        for name,(a,b) in zip(document["variables"],root):
            require(compare(a,point[name],budget)<=0 and compare(point[name],b,budget)<=0,
                    "witness outside declared box")
        actual=evaluate_original(document["polynomial"],point,budget)
        require(actual[0]<0 and actual==as_pair(witness["value"]),
                "witness does not independently refute box nonnegativity")
        require(cert["leaves"] is None,"rejected certificate cannot include proof partition")
    return cert["status"],budget.ops



def certificate_verification_report(raw,schema,cert_raw,cert_schema,assertion_pin,schema_pin,cert_schema_pin,cert_pin):
    """Produce canonical report only from independently verified box evidence."""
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
        schema=pinned_bytes(BOX_SCHEMA,args.schema_sha256,MAX_INPUT)
        cert_schema=pinned_bytes(CERT_SCHEMA,args.certificate_schema_sha256,MAX_INPUT)
        if args.command=="create":
            result=produce_box(raw,schema)
            require(result["status"]==args.expect_status,"actual box outcome differs from independent expectation")
            if result["status"]=="INCONCLUSIVE":
                output={"format":RESULT_FORMAT,"status":"INCONCLUSIVE","certificate_issued":False,
                        "resource_limit":result["resource_limit"],"assertion_sha256":args.input_sha256,
                        "nonnegativity_established":False,"canonical_promotion_authorized":False}
                code=1
            else:
                output={k:result[k] for k in ("claim_id","variables","box","status","root_tensor_coefficients","counterexample")}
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
        parser.error("box or certificate schema validation failed")
    except (OSError,ValueError,TypeError,KeyError,RecursionError) as exc:
        parser.error(f"box certificate failed: {exc}")
    sys.stdout.buffer.write(data)
    return code


if __name__=="__main__":
    raise SystemExit(main())
