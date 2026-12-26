"""Sufficient exact tensor Bernstein nonnegativity proof on a bivariate rational box."""
import argparse
from fractions import Fraction
from itertools import product
from math import comb
from pathlib import Path
import sys

from jsonschema import Draft202012Validator,ValidationError

from axiom.bernstein_interval import endpoint,midpoint,power,bisect_coefficients
from axiom.exact import digest,encoded
from axiom.exact_cli import load_json
from axiom.plan_receipt import pinned_bytes
from axiom.polynomial_identity import (
    FORMAT as IDENTITY_FORMAT, MAX_INPUT, MAX_REPORT, Budget, ResourceLimit,
    validate_ast, normalize, direct, wire,
)
from axiom.rational_check import rational
from axiom.validate import SCHEMA_PATH

FORMAT="AXIOM-BIVARIATE-NONNEGATIVITY/0.1"
RESULT_FORMAT="AXIOM-BIVARIATE-NONNEGATIVITY-RESULT/0.1"
BOX_SCHEMA=SCHEMA_PATH.with_name("bivariate-nonnegativity-0.1.schema.json")
MAX_DEPTH=8
MAX_LEAVES=2**MAX_DEPTH


def prepare(raw,schema):
    document=load_json(raw)
    if not isinstance(document,dict) or set(document)!={"format","claim_id","variables","box","polynomial"}:
        raise ValueError("unexpected bivariate box claim fields")
    if document["format"]!=FORMAT:
        raise ValueError("unsupported bivariate box claim")
    names=document["variables"]
    if not isinstance(names,list) or len(names)!=2:
        raise ValueError("exactly two declared formal variables required")
    if not isinstance(document["box"],list) or len(document["box"])!=2:
        raise ValueError("expected two exact ordered intervals")
    box=[]
    for interval in document["box"]:
        if not isinstance(interval,dict) or set(interval)!={"lower","upper"}:
            raise ValueError("invalid box interval")
        a,b=endpoint(interval["lower"]),endpoint(interval["upper"])
        if a>=b:
            raise ValueError("expected strictly increasing closed rational intervals")
        box.append((a,b))
    wrapped={"format":IDENTITY_FORMAT,"claim_id":document["claim_id"],"variables":names,
             "left":document["polynomial"],"right":{"op":"const","value":{"num":0,"den":1}}}
    validate_ast(wrapped,{"type":"object"})
    Draft202012Validator(load_json(schema)).validate(document)
    return document,tuple(box)


def tensor_coefficients(poly,box,budget):
    """Power substitution and separable conversion to a tensor Bernstein basis."""
    nx=max((key[0] for key in poly),default=0)
    ny=max((key[1] for key in poly),default=0)
    # Total-degree≤8 normalization bounds both dimensions by 9 before allocation.
    (a,b),(c,d)=box
    wx,wy=budget.add(b,-a),budget.add(d,-c)
    q=[[Fraction(0) for _ in range(ny+1)] for _ in range(nx+1)]
    for (kx,ky),coefficient in poly.items():
        for i in range(kx+1):
            xterm=budget.multiply(Fraction(comb(kx,i)),power(a,kx-i,budget))
            xterm=budget.multiply(xterm,power(wx,i,budget))
            for j in range(ky+1):
                yterm=budget.multiply(Fraction(comb(ky,j)),power(c,ky-j,budget))
                yterm=budget.multiply(yterm,power(wy,j,budget))
                term=budget.multiply(budget.multiply(coefficient,xterm),yterm)
                q[i][j]=budget.add(q[i][j],term)
    # Convert first x, then y. Each matrix is at most 9×9.
    intermediate=[[Fraction(0) for _ in range(ny+1)] for _ in range(nx+1)]
    for k in range(nx+1):
        for j in range(ny+1):
            for i in range(k+1):
                term=budget.multiply(q[i][j],Fraction(comb(k,i),comb(nx,i)))
                intermediate[k][j]=budget.add(intermediate[k][j],term)
    out=[[Fraction(0) for _ in range(ny+1)] for _ in range(nx+1)]
    for k in range(nx+1):
        for l in range(ny+1):
            for j in range(l+1):
                term=budget.multiply(intermediate[k][j],Fraction(comb(l,j),comb(ny,j)))
                out[k][l]=budget.add(out[k][l],term)
    return out


def split_tensor(coeff,axis,budget):
    """De Casteljau half subdivision independently along columns or rows."""
    if axis==1:
        pairs=[bisect_coefficients(row,budget) for row in coeff]
        return [left for left,_ in pairs],[right for _,right in pairs]
    pairs=[bisect_coefficients(col,budget) for col in zip(*coeff)]
    return [list(row) for row in zip(*(left for left,_ in pairs))], [list(row) for row in zip(*(right for _,right in pairs))]


def split_box(box,axis,budget):
    lo,hi=box[axis]
    mid=midpoint(lo,hi,budget)
    lower=list(box);upper=list(box)
    lower[axis]=(lo,mid);upper[axis]=(mid,hi)
    return tuple(lower),tuple(upper)


def wire_box(box):
    return [{"lower":wire(a),"upper":wire(b)} for a,b in box]


def wire_coefficients(coeff):
    return [[wire(x) for x in row] for row in coeff]


def check_cover(root,leaves,budget):
    """Reconstruct complete binary dyadic partition; do not infer cover from area."""
    paths={leaf["path"]:leaf for leaf in leaves}
    if not 1<=len(leaves)<=MAX_LEAVES or len(paths)!=len(leaves):
        raise ValueError("internal duplicate or excessive box leaves")
    if [leaf["path"] for leaf in leaves]!=sorted(paths):
        raise ValueError("internal box leaves out of order")
    visited=set()
    stack=[("",root)]
    while stack:
        path,box=stack.pop()
        if path in paths:
            leaf=paths[path]
            if leaf["box"]!=wire_box(box):
                raise ValueError("internal dyadic box coordinate mismatch")
            visited.add(path)
        else:
            if len(path)>=MAX_DEPTH or not any(k.startswith(path) for k in paths):
                raise ValueError("internal box partition missing branch")
            lower,upper=split_box(box,len(path)%2,budget)
            stack.append((path+"1",upper))
            stack.append((path+"0",lower))
    if visited!=set(paths):
        raise ValueError("internal box partition overlap or unreachable descendant")


def inspect_box(document,root,coefficients,budget):
    stack=[("",root,coefficients)]
    leaves=[]
    while stack:
        path,box,coeff=stack.pop()
        if all(x>=0 for row in coeff for x in row):
            leaves.append({"path":path,"box":wire_box(box),"status":"BERNSTEIN_NONNEGATIVE",
                           "coefficients":wire_coefficients(coeff)})
            continue
        mid=tuple(midpoint(a,b,budget) for a,b in box)
        # A negative tensor coefficient is not a negative evaluation.
        for point in (mid,*product(*box)):
            actual=direct(document["polynomial"],dict(zip(document["variables"],point)),budget)
            if actual<0:
                return None,{"assignment":{name:wire(value) for name,value in zip(document["variables"],point)},
                             "value":wire(actual)}
        if len(path)==MAX_DEPTH:
            leaves.append({"path":path,"box":wire_box(box),"status":"UNRESOLVED",
                           "coefficients":wire_coefficients(coeff)})
            continue
        axis=len(path)%2
        lower,upper=split_box(box,axis,budget)
        left,right=split_tensor(coeff,axis,budget)
        stack.append((path+"1",upper,right));stack.append((path+"0",lower,left))
    check_cover(root,leaves,budget)
    return leaves,None


def verify(raw,schema):
    document,box=prepare(raw,schema)
    budget=Budget()
    result={"format":RESULT_FORMAT,"claim_id":document["claim_id"],"variables":document["variables"],
            "assertion_sha256":digest(raw),"schema_sha256":digest(schema),"box":wire_box(box),
            "scope":"exact nonnegativity over declared closed bivariate rational box",
            "root_tensor_coefficients":None,"leaves":None,"coverage_complete":False,"counterexample":None,
            "status":"INCONCLUSIVE","resource_limit":None,"nonnegativity_established":False,
            "scientific_truth_established":False,"producer_authenticated":False,"canonical_promotion_authorized":False}
    try:
        polynomial=normalize(document["polynomial"],document["variables"],budget)
        coefficients=tensor_coefficients(polynomial,box,budget)
        leaves,counterexample=inspect_box(document,box,coefficients,budget)
        result["root_tensor_coefficients"]=wire_coefficients(coefficients)
        if counterexample is not None:
            result.update(status="REJECTED",counterexample=counterexample)
        else:
            proven=all(leaf["status"]=="BERNSTEIN_NONNEGATIVE" for leaf in leaves)
            result.update(leaves=leaves,coverage_complete=True,nonnegativity_established=proven,
                          status="ACCEPTED" if proven else "INCONCLUSIVE",
                          resource_limit=None if proven else "subdivision_depth_limit")
    except ResourceLimit as exc:
        result.update(resource_limit=str(exc),status="INCONCLUSIVE",nonnegativity_established=False,
                      root_tensor_coefficients=None,leaves=None,coverage_complete=False,counterexample=None)
    result["arithmetic_operations"]=budget.operations
    if len(encoded(result))+1>MAX_REPORT:
        result.update(resource_limit="report_limit",status="INCONCLUSIVE",nonnegativity_established=False,
                      root_tensor_coefficients=None,leaves=None,coverage_complete=False,counterexample=None)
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
        schema=pinned_bytes(BOX_SCHEMA,args.schema_sha256,MAX_INPUT)
        result=verify(raw,schema)
        if result["status"]!=args.expect_status:
            raise ValueError("actual box outcome differs from independent expectation")
        output=encoded(result)+b"\n"
        if args.compare_report is not None and pinned_bytes(args.compare_report,args.report_sha256,MAX_REPORT)!=output:
            raise ValueError("saved box report differs from independently recomputed bytes")
    except ValidationError:
        parser.error("bivariate polynomial box schema validation failed")
    except (OSError,ValueError,TypeError,KeyError,RecursionError) as exc:
        parser.error(f"polynomial box check failed: {exc}")
    sys.stdout.buffer.write(output)
    return 0


if __name__=="__main__":
    raise SystemExit(main())
