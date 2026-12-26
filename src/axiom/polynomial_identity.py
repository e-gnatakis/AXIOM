"""Prove bounded formal polynomial identities by exact sparse normalization over Q."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import re
import sys

from jsonschema import Draft202012Validator, ValidationError

from axiom.exact import digest, encoded
from axiom.exact_cli import load_json
from axiom.plan_receipt import pinned_bytes
from axiom.rational_check import rational, wire
from axiom.validate import SCHEMA_PATH

FORMAT = "AXIOM-POLYNOMIAL-IDENTITY/0.1"
RESULT_FORMAT = "AXIOM-POLYNOMIAL-IDENTITY-RESULT/0.1"
IDENTITY_SCHEMA = SCHEMA_PATH.with_name("polynomial-identity-0.1.schema.json")
MAX_INPUT = 64 * 1024
MAX_REPORT = 512 * 1024
MAX_NODES = 128
MAX_DEPTH = 12
MAX_DEGREE = 8
MAX_TERMS = 256
MAX_OPERATIONS = 65536
MAX_BITS = 4096
MAX_VARS = 4
NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,31}")
CLAIM = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,159}")


class ResourceLimit(Exception):
    pass


class Budget:
    def __init__(self):
        self.operations = 0

    def operation(self):
        if self.operations >= MAX_OPERATIONS:
            raise ResourceLimit("operation_limit")
        self.operations += 1

    def bounded(self,value):
        if abs(value.numerator).bit_length()>MAX_BITS or value.denominator.bit_length()>MAX_BITS:
            raise ResourceLimit("coefficient_bit_limit")
        return value

    def add(self,a,b):
        self.operation()
        return self.bounded(a+b)

    def multiply(self,a,b):
        self.operation()
        return self.bounded(a*b)


def validate_ast(document,schema):
    """Bound and validate the whole tree iteratively before recursive schema validation."""
    if not isinstance(document,dict) or set(document)!={"format","claim_id","variables","left","right"}:
        raise ValueError("unexpected identity fields")
    if document["format"]!=FORMAT or not isinstance(document["claim_id"],str) or not CLAIM.fullmatch(document["claim_id"]):
        raise ValueError("invalid identity format or claim ID")
    names=document["variables"]
    if (not isinstance(names,list) or not 1<=len(names)<=MAX_VARS or
            not all(isinstance(n,str) and NAME.fullmatch(n) for n in names) or len(set(names))!=len(names)):
        raise ValueError("expected distinct declared formal variables")
    stack=[(document["right"],1),(document["left"],1)]
    count=0
    while stack:
        node,depth=stack.pop()
        count+=1
        if depth>MAX_DEPTH or count>MAX_NODES:
            raise ValueError("expression exceeds AST depth/node limit")
        if not isinstance(node,dict) or not isinstance(node.get("op"),str):
            raise ValueError("invalid expression node")
        op=node["op"]
        if op=="const":
            if set(node)!={"op","value"} or not isinstance(node["value"],dict) or set(node["value"])!={"num","den"}:
                raise ValueError("invalid rational constant node")
            n,d=node["value"]["num"],node["value"]["den"]
            if type(n) is not int or type(d) is not int or abs(n)>10**9 or not 1<=d<=10**9:
                raise ValueError("constant exceeds rational literal bound")
            rational(node["value"])
        elif op=="var":
            if set(node)!={"op","name"} or node["name"] not in names:
                raise ValueError("undeclared formal variable")
        elif op in ("add","mul"):
            if set(node)!={"op","args"} or not isinstance(node["args"],list) or not 2<=len(node["args"])<=8:
                raise ValueError("invalid bounded expression operand array")
            stack.extend((child,depth+1) for child in reversed(node["args"]))
        elif op=="pow":
            if (set(node)!={"op","base","exponent"} or type(node["exponent"]) is not int
                    or not 0<=node["exponent"]<=MAX_DEGREE):
                raise ValueError("expected nonnegative bounded integer power")
            stack.append((node["base"],depth+1))
        else:
            raise ValueError("unsupported polynomial operation")
    Draft202012Validator(schema).validate(document)
    return names


def accumulate(poly,key,value,budget):
    if not value:
        return
    if sum(key)>MAX_DEGREE:
        raise ResourceLimit("degree_limit")
    total=budget.add(poly.get(key,Fraction(0)),value)
    if total:
        if key not in poly and len(poly)>=MAX_TERMS:
            raise ResourceLimit("term_limit")
        poly[key]=total
    else:
        poly.pop(key,None)


def combine(a,b,budget,sign=1):
    out=dict(a)
    for k,v in b.items():
        accumulate(out,k,sign*v,budget)
    return out


def multiply(a,b,budget):
    out={}
    for ka,va in a.items():
        for kb,vb in b.items():
            k=tuple(x+y for x,y in zip(ka,kb))
            if sum(k)>MAX_DEGREE:
                raise ResourceLimit("degree_limit")
            accumulate(out,k,budget.multiply(va,vb),budget)
    return out


def normalize(node,names,budget):
    zero=(0,)*len(names)
    one={zero:Fraction(1)}
    op=node["op"]
    if op=="const":
        value=rational(node["value"])
        return {zero:value} if value else {}
    if op=="var":
        return {tuple(int(n==node["name"]) for n in names):Fraction(1)}
    if op=="pow":
        base=normalize(node["base"],names,budget)
        out=one
        for _ in range(node["exponent"]):
            out=multiply(out,base,budget)
        return out
    out={} if op=="add" else one
    for child in node["args"]:
        actual=normalize(child,names,budget)
        out=combine(out,actual,budget) if op=="add" else multiply(out,actual,budget)
    return out


def specialize(poly,index,value,budget):
    out={}
    for key,coefficient in poly.items():
        power=key[index]
        newkey=key[:index]+(0,)+key[index+1:]
        accumulate(out,newkey,budget.multiply(coefficient,Fraction(value**power)),budget)
    return out


def witness(poly,names,budget):
    """At each variable choose a point preserving a nonzero polynomial."""
    assignment={}
    for index,name in enumerate(names):
        degree=max(k[index] for k in poly)
        for value in range(degree+1):
            candidate=specialize(poly,index,value,budget)
            if candidate:
                assignment[name]=Fraction(value)
                poly=candidate
                break
        else:
            raise ValueError("nonzero polynomial specialization invariant failed")
    return assignment


def direct(node,assignment,budget):
    """Independent expression evaluation, never reuse normalized coefficients."""
    op=node["op"]
    if op=="const":
        return rational(node["value"])
    if op=="var":
        return assignment[node["name"]]
    if op=="pow":
        base=direct(node["base"],assignment,budget)
        value=Fraction(1)
        for _ in range(node["exponent"]):
            value=budget.multiply(value,base)
        return value
    value=Fraction(0 if op=="add" else 1)
    for child in node["args"]:
        term=direct(child,assignment,budget)
        value=budget.add(value,term) if op=="add" else budget.multiply(value,term)
    return value


def terms(poly,names):
    return [{"powers":{n:e for n,e in zip(names,key) if e},"coefficient":wire(value)}
            for key,value in sorted(poly.items())]


def verify(raw,schema):
    document=load_json(raw)
    names=validate_ast(document,load_json(schema))
    budget=Budget()
    result={"format":RESULT_FORMAT,"claim_id":document["claim_id"],"variables":names,
            "assertion_sha256":digest(raw),
            "schema_sha256":digest(schema),
            "scope":"formal polynomial identity over Q in declared variables",
            "left_terms":None,"right_terms":None,"difference_terms":None,"counterexample":None,
            "resource_limit":None,"status":"INCONCLUSIVE","polynomial_identity_established":False,
            "scientific_truth_established":False,"producer_authenticated":False,
            "canonical_promotion_authorized":False}
    try:
        left=normalize(document["left"],names,budget)
        right=normalize(document["right"],names,budget)
        diff=combine(left,right,budget,-1)
        if diff:
            point=witness(diff,names,budget)
            lhs=direct(document["left"],point,budget)
            rhs=direct(document["right"],point,budget)
            if lhs==rhs:
                raise ValueError("nonzero specialization disagrees with direct expression")
            result["counterexample"]={"assignment":{k:wire(v) for k,v in point.items()},
                                       "left":wire(lhs),"right":wire(rhs)}
            result["status"]="REJECTED"
        else:
            result["status"]="ACCEPTED"
            result["polynomial_identity_established"]=True
        result.update(left_terms=terms(left,names),right_terms=terms(right,names),difference_terms=terms(diff,names))
    except ResourceLimit as exc:
        # Never publish partial symbolic coefficients or a fabricated witness.
        result.update(resource_limit=str(exc),status="INCONCLUSIVE",polynomial_identity_established=False,
                      left_terms=None,right_terms=None,difference_terms=None,counterexample=None)
    result["arithmetic_operations"]=budget.operations
    if len(encoded(result))+1>MAX_REPORT:
        result.update(resource_limit="report_limit",status="INCONCLUSIVE",polynomial_identity_established=False,
                      left_terms=None,right_terms=None,difference_terms=None,counterexample=None)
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
        schema=pinned_bytes(IDENTITY_SCHEMA,args.schema_sha256,MAX_INPUT)
        result=verify(raw,schema)
        if result["status"]!=args.expect_status:
            raise ValueError("actual identity outcome differs from independent expectation")
        output=encoded(result)+b"\n"
        if len(output)>MAX_REPORT:
            raise ValueError("identity result exceeds report size limit")
        if args.compare_report is not None and pinned_bytes(args.compare_report,args.report_sha256,MAX_REPORT)!=output:
            raise ValueError("saved identity report differs from independently recomputed bytes")
    except ValidationError:
        parser.error("polynomial identity schema validation failed")
    except (OSError,ValueError,TypeError,KeyError,RecursionError) as exc:
        parser.error(f"polynomial identity check failed: {exc}")
    sys.stdout.buffer.write(output)
    return 0


if __name__=="__main__":
    raise SystemExit(main())
