"""Sufficient exact Bernstein nonnegativity proof on a closed rational interval."""
import argparse
from fractions import Fraction
from math import comb
from pathlib import Path
import sys

from jsonschema import Draft202012Validator, ValidationError

from axiom.exact import digest, encoded
from axiom.exact_cli import load_json
from axiom.plan_receipt import pinned_bytes
from axiom.polynomial_identity import (
    FORMAT as IDENTITY_FORMAT, MAX_INPUT, MAX_REPORT,
    Budget, ResourceLimit, validate_ast, normalize, direct, wire,
)
from axiom.validate import SCHEMA_PATH
from axiom.rational_check import rational

FORMAT="AXIOM-POLYNOMIAL-NONNEGATIVITY/0.1"
RESULT_FORMAT="AXIOM-POLYNOMIAL-NONNEGATIVITY-RESULT/0.1"
INTERVAL_SCHEMA=SCHEMA_PATH.with_name("polynomial-nonnegativity-0.1.schema.json")
MAX_SUBDIVISION_DEPTH=6


def endpoint(value):
    if not isinstance(value,dict) or set(value)!={"num","den"}:
        raise ValueError("invalid rational interval endpoint")
    n,d=value["num"],value["den"]
    if type(n) is not int or type(d) is not int or abs(n)>10**9 or not 1<=d<=10**9:
        raise ValueError("rational interval endpoint exceeds literal bound")
    return rational(value)


def prepare(raw,schema):
    document=load_json(raw)
    if not isinstance(document,dict) or set(document)!={"format","claim_id","variable","interval","polynomial"}:
        raise ValueError("unexpected interval claim fields")
    if document["format"]!=FORMAT:
        raise ValueError("unsupported polynomial interval claim")
    interval=document["interval"]
    if not isinstance(interval,dict) or set(interval)!={"lower","upper"}:
        raise ValueError("invalid interval")
    a,b=endpoint(interval["lower"]),endpoint(interval["upper"])
    if a>=b:
        raise ValueError("expected strictly increasing closed rational interval")
    # Use the existing bounded AST preflight before recursively applying this
    # profile's independently pinned schema. The synthetic zero consumes one
    # node from the same structural budget; no identity solver is executed.
    wrapped={"format":IDENTITY_FORMAT,"claim_id":document["claim_id"],"variables":[document["variable"]],
             "left":document["polynomial"],"right":{"op":"const","value":{"num":0,"den":1}}}
    validate_ast(wrapped,{"type":"object"})
    Draft202012Validator(load_json(schema)).validate(document)
    return document,a,b


def power(value,exponent,budget):
    out=Fraction(1)
    for _ in range(exponent):
        out=budget.multiply(out,value)
    return out


def bernstein_coefficients(poly,a,b,budget):
    """Exact substitution followed by conversion from power to Bernstein basis."""
    n=max((key[0] for key in poly),default=0)
    width=budget.add(b,-a)
    q=[Fraction(0)]*(n+1)
    for (k,),coefficient in poly.items():
        for j in range(k+1):
            value=budget.multiply(coefficient,Fraction(comb(k,j)))
            value=budget.multiply(value,power(a,k-j,budget))
            value=budget.multiply(value,power(width,j,budget))
            q[j]=budget.add(q[j],value)
    out=[]
    for k in range(n+1):
        value=Fraction(0)
        for j in range(k+1):
            value=budget.add(value,budget.multiply(q[j],Fraction(comb(k,j),comb(n,j))))
        out.append(value)
    return out


def midpoint(a,b,budget):
    return budget.multiply(budget.add(a,b),Fraction(1,2))


def bisect_coefficients(coefficients,budget):
    """Exact de Casteljau half subdivision, preserving the polynomial."""
    row=list(coefficients)
    left,right=[row[0]],[row[-1]]
    while len(row)>1:
        row=[midpoint(a,b,budget) for a,b in zip(row,row[1:])]
        left.append(row[0]);right.append(row[-1])
    return left,list(reversed(right))


def inspect_interval(document,a,b,root_coeff,budget):
    stack=[(a,b,root_coeff,0)]
    leaves=[]
    while stack:
        lo,hi,coeff,depth=stack.pop()
        if all(x>=0 for x in coeff):
            leaves.append({"lower":wire(lo),"upper":wire(hi),"depth":depth,
                           "status":"BERNSTEIN_NONNEGATIVE","coefficients":[wire(x) for x in coeff]})
            continue
        mid=midpoint(lo,hi,budget)
        # Negative Bernstein coefficients are not sufficient for rejection.
        # Evaluate the original AST exactly, not the normalized surrogate.
        for point in (lo,mid,hi):
            actual=direct(document["polynomial"],{document["variable"]:point},budget)
            if actual<0:
                return None,{"assignment":{document["variable"]:wire(point)},"value":wire(actual)}
        if depth==MAX_SUBDIVISION_DEPTH:
            leaves.append({"lower":wire(lo),"upper":wire(hi),"depth":depth,
                           "status":"UNRESOLVED","coefficients":[wire(x) for x in coeff]})
            continue
        left,right=bisect_coefficients(coeff,budget)
        stack.append((mid,hi,right,depth+1))
        stack.append((lo,mid,left,depth+1))
    # Exact closed leaves form a partition, overlap only at boundaries.
    current=a
    for leaf in leaves:
        lower,upper=rational(leaf["lower"]),rational(leaf["upper"])
        if lower!=current or lower>=upper:
            raise ValueError("internal interval coverage invariant failed")
        current=upper
    if current!=b:
        raise ValueError("internal interval coverage incomplete")
    return leaves,None


def verify(raw,schema):
    document,a,b=prepare(raw,schema)
    budget=Budget()
    result={"format":RESULT_FORMAT,"claim_id":document["claim_id"],"variable":document["variable"],
            "assertion_sha256":digest(raw),"schema_sha256":digest(schema),
            "interval":{"lower":wire(a),"upper":wire(b)},"scope":"exact nonnegativity on declared closed rational interval",
            "root_bernstein_coefficients":None,"leaves":None,"coverage_complete":False,"counterexample":None,
            "status":"INCONCLUSIVE","resource_limit":None,"nonnegativity_established":False,
            "scientific_truth_established":False,"producer_authenticated":False,"canonical_promotion_authorized":False}
    try:
        polynomial=normalize(document["polynomial"],[document["variable"]],budget)
        coefficients=bernstein_coefficients(polynomial,a,b,budget)
        leaves,counterexample=inspect_interval(document,a,b,coefficients,budget)
        result["root_bernstein_coefficients"]=[wire(c) for c in coefficients]
        if counterexample is not None:
            result.update(status="REJECTED",counterexample=counterexample)
        else:
            proven=all(leaf["status"]=="BERNSTEIN_NONNEGATIVE" for leaf in leaves)
            result.update(leaves=leaves,coverage_complete=True,nonnegativity_established=proven,
                          status="ACCEPTED" if proven else "INCONCLUSIVE",
                          resource_limit=None if proven else "subdivision_depth_limit")
    except ResourceLimit as exc:
        result.update(resource_limit=str(exc),status="INCONCLUSIVE",nonnegativity_established=False,
                      root_bernstein_coefficients=None,leaves=None,coverage_complete=False,counterexample=None)
    result["arithmetic_operations"]=budget.operations
    if len(encoded(result))+1>MAX_REPORT:
        result.update(resource_limit="report_limit",status="INCONCLUSIVE",nonnegativity_established=False,
                      root_bernstein_coefficients=None,leaves=None,coverage_complete=False,counterexample=None)
    return result


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assertion",type=Path)
    parser.add_argument("--input-sha256",required=True)
    parser.add_argument("--schema-sha256",required=True)
    parser.add_argument("--expect-status",required=True,choices=("ACCEPTED","REJECTED","INCONCLUSIVE"))
    parser.add_argument("--compare-report",type=Path)
    parser.add_argument("--report-sha256")
    args=parser.parse_args(argv)
    try:
        if (args.compare_report is None)!=(args.report_sha256 is None):
            raise ValueError("saved report requires independent raw digest")
        raw=pinned_bytes(args.assertion,args.input_sha256,MAX_INPUT)
        schema=pinned_bytes(INTERVAL_SCHEMA,args.schema_sha256,MAX_INPUT)
        result=verify(raw,schema)
        if result["status"]!=args.expect_status:
            raise ValueError("actual interval outcome differs from independent expectation")
        output=encoded(result)+b"\n"
        if args.compare_report is not None and pinned_bytes(args.compare_report,args.report_sha256,MAX_REPORT)!=output:
            raise ValueError("saved interval report differs from independently recomputed bytes")
    except ValidationError:
        parser.error("polynomial interval schema validation failed")
    except (OSError,ValueError,TypeError,KeyError,RecursionError) as exc:
        parser.error(f"polynomial interval check failed: {exc}")
    sys.stdout.buffer.write(output)
    return 0


if __name__=="__main__":
    raise SystemExit(main())
