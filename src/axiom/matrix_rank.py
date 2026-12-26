"""Verify exact bounded rational matrix rank using a minor and factorization."""
import argparse
from fractions import Fraction
from math import gcd
from pathlib import Path
import re
import sys

from jsonschema import Draft202012Validator, ValidationError

from axiom.exact import digest, encoded
from axiom.exact_cli import load_json
from axiom.plan_receipt import pinned_bytes
from axiom.validate import SCHEMA_PATH
from axiom.rational_check import rational, wire

FORMAT = "AXIOM-MATRIX-RANK/0.1"
EVIDENCE_FORMAT = "AXIOM-MATRIX-RANK-EVIDENCE/0.1"
RESULT_FORMAT = "AXIOM-MATRIX-RANK-RESULT/0.1"
ASSERTION_SCHEMA = SCHEMA_PATH.with_name("matrix-rank-0.1.schema.json")
EVIDENCE_SCHEMA = SCHEMA_PATH.with_name("matrix-rank-evidence-0.1.schema.json")
MAX_INPUT = 64 * 1024
MAX_REPORT = 64 * 1024
MAX_DIMENSION = 8
MAX_LITERAL = 10**9
MAX_BITS = 1024
MAX_OPERATIONS = 4096


class ResourceLimit(ValueError):
    pass


class Budget:
    def __init__(self):
        self.operations = 0

    def tick(self):
        if self.operations >= MAX_OPERATIONS:
            raise ResourceLimit("operation_limit")
        self.operations += 1

    def bounded(self, value):
        if abs(value).bit_length() > MAX_BITS:
            raise ResourceLimit("intermediate_bit_limit")
        return value

    def mul(self, a, b):
        self.tick()
        # If both nonzero, a product needs at least sum(bits)-1 bits.
        if a and b and abs(a).bit_length()+abs(b).bit_length()-1 > MAX_BITS:
            raise ResourceLimit("intermediate_bit_limit")
        return self.bounded(a*b)

    def add(self, a, b):
        self.tick()
        return self.bounded(a+b)

    def div(self, a, b):
        self.tick()
        q, r = divmod(a,b)
        if r:
            raise ValueError("fraction-free division invariant failed")
        return self.bounded(q)

    def rational_mul(self, a, b):
        # Cross-cancel before allocating products, and bound every integer.
        g1=gcd(abs(a.numerator),b.denominator)
        g2=gcd(abs(b.numerator),a.denominator)
        return Fraction(self.mul(a.numerator//g1,b.numerator//g2),
                        self.mul(a.denominator//g2,b.denominator//g1))

    def rational_add(self, a, b):
        g=gcd(a.denominator,b.denominator)
        n=self.add(self.mul(a.numerator,b.denominator//g),self.mul(b.numerator,a.denominator//g))
        d=self.mul(a.denominator//g,b.denominator)
        return Fraction(n,d)


def parse_matrix(rows, height, width):
    if len(rows)!=height or any(len(row)!=width for row in rows):
        raise ValueError("matrix dimensions differ from explicit shape")
    matrix=[]
    for row in rows:
        parsed=[]
        for item in row:
            n,d=item["num"],item["den"]
            if type(n) is not int or type(d) is not int or abs(n)>MAX_LITERAL or not 1<=d<=MAX_LITERAL:
                raise ValueError("invalid bounded rational literal")
            parsed.append(rational(item))
        matrix.append(tuple(parsed))
    return tuple(matrix)


def prepare_assertion(raw,schema):
    if not 0<len(raw)<=MAX_INPUT or not 0<len(schema)<=MAX_INPUT:
        raise ValueError("matrix assertion/schema byte limit")
    doc=load_json(raw)
    Draft202012Validator(load_json(schema)).validate(doc)
    if doc["format"]!=FORMAT or doc["field"]!="Q" or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,159}",doc["claim_id"]):
        raise ValueError("invalid rational matrix claim identity")
    m=len(doc["matrix"]);n=len(doc["matrix"][0]);claim=doc["claimed_rank"]
    if not 1<=m<=MAX_DIMENSION or not 1<=n<=MAX_DIMENSION or type(claim) is not int or not 0<=claim<=min(m,n):
        raise ValueError("invalid matrix dimensions or claimed rank")
    return doc,parse_matrix(doc["matrix"],m,n),m,n


def prepare_evidence(raw,schema,assertion_raw,m,n):
    if not 0<len(raw)<=MAX_INPUT or not 0<len(schema)<=MAX_INPUT:
        raise ValueError("matrix evidence/schema byte limit")
    doc=load_json(raw)
    Draft202012Validator(load_json(schema)).validate(doc)
    if doc["format"]!=EVIDENCE_FORMAT or doc["assertion_sha256"]!=digest(assertion_raw):
        raise ValueError("matrix evidence assertion binding mismatch")
    r=doc["rank"]
    if type(r) is not int or not 0<=r<=min(m,n):
        raise ValueError("invalid evidence rank")
    rows,cols=doc["minor_rows"],doc["minor_columns"]
    for indices,bound in ((rows,m),(cols,n)):
        if len(indices)!=r or any(type(i) is not int or not 0<=i<bound for i in indices) or indices!=sorted(set(indices)):
            raise ValueError("minor indices must be sorted distinct in-range integers")
    u=parse_matrix(doc["left_factor"],m,r)
    v=parse_matrix(doc["right_factor"],r,n)
    return r,rows,cols,u,v


def minor_determinant(a,rows,cols,budget):
    """Clear each selected row's denominators; pivoted integer Bareiss."""
    r=len(rows)
    if not r:
        return Fraction(1)  # empty minor convention, only for rank zero
    cleared=[];scales=[]
    for i in rows:
        selected=[a[i][j] for j in cols]
        scale=1
        for x in selected:
            scale=budget.mul(scale//gcd(scale,x.denominator),x.denominator)
        scales.append(scale)
        cleared.append([budget.mul(x.numerator,scale//x.denominator) for x in selected])
    sign=1;prev=1
    for k in range(r-1):
        p=next((i for i in range(k,r) if cleared[i][k]),None)
        if p is None:
            return Fraction(0)
        if p!=k:
            cleared[k],cleared[p]=cleared[p],cleared[k];sign=-sign
        pivot=cleared[k][k]
        for i in range(k+1,r):
            for j in range(k+1,r):
                top=budget.add(budget.mul(cleared[i][j],pivot),-budget.mul(cleared[i][k],cleared[k][j]))
                cleared[i][j]=budget.div(top,prev)
            cleared[i][k]=0
        prev=pivot
    result=Fraction(sign*cleared[-1][-1])
    # Sequential exact cancellation avoids needlessly large scale products.
    for scale in scales:
        result=budget.rational_mul(result,Fraction(1,scale))
    return result


def check_factorization(a,u,v,m,n,r,budget):
    for i in range(m):
        for j in range(n):
            total=Fraction(0)
            for k in range(r):
                total=budget.rational_add(total,budget.rational_mul(u[i][k],v[k][j]))
            if total!=a[i][j]:
                return False
    return True


def verify(raw,schema,evidence_raw,evidence_schema):
    if not 0<len(evidence_schema)<=MAX_INPUT:
        raise ValueError("matrix evidence schema byte limit")
    doc,a,m,n=prepare_assertion(raw,schema)
    evidence=None if evidence_raw is None else prepare_evidence(evidence_raw,evidence_schema,raw,m,n)
    result={"format":RESULT_FORMAT,"claim_id":doc["claim_id"],"field":"Q","shape":[m,n],
            "assertion_sha256":digest(raw),"assertion_schema_sha256":digest(schema),
            "evidence_sha256":None if evidence_raw is None else digest(evidence_raw),"evidence_schema_sha256":digest(evidence_schema),
            "claimed_rank":doc["claimed_rank"],"verified_rank":None,"minor_determinant":None,
            "status":"INCONCLUSIVE","certificate_status":"NO_EVIDENCE" if evidence is None else "INVALID_EVIDENCE",
            "reason":"no_evidence" if evidence is None else None,"rank_established":False,"claim_established":False,
            "scientific_truth_established":False,"producer_authenticated":False,"canonical_promotion_authorized":False,
            "numerical_conditioning_assessed":False,"solver_completeness_claimed":False}
    budget=Budget()
    if evidence is not None:
        r,rows,cols,u,v=evidence
        try:
            determinant=minor_determinant(a,rows,cols,budget)
            if not determinant:
                result["reason"]="selected_minor_is_zero"
            elif not check_factorization(a,u,v,m,n,r,budget):
                result["reason"]="factorization_differs_from_matrix"
            else:
                holds=doc["claimed_rank"]==r
                result.update(status="ACCEPTED" if holds else "REJECTED",certificate_status="CERTIFICATE_VALID",
                              verified_rank=r,minor_determinant=wire(determinant),rank_established=True,claim_established=holds)
        except ResourceLimit as exc:
            result.update(certificate_status="RESOURCE_LIMIT",reason=str(exc))
    result["arithmetic_operations"]=budget.operations
    if len(encoded(result))+1>MAX_REPORT:
        raise ValueError("matrix rank report byte limit")
    return result


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assertion",type=Path)
    parser.add_argument("--input-sha256",required=True)
    parser.add_argument("--schema-sha256",required=True)
    parser.add_argument("--evidence",type=Path)
    parser.add_argument("--evidence-sha256")
    parser.add_argument("--evidence-schema-sha256",required=True)
    parser.add_argument("--expect-status",required=True,choices=("ACCEPTED","REJECTED","INCONCLUSIVE"))
    parser.add_argument("--compare-report",type=Path)
    parser.add_argument("--report-sha256")
    args=parser.parse_args(argv)
    try:
        if (args.evidence is None)!=(args.evidence_sha256 is None) or (args.compare_report is None)!=(args.report_sha256 is None):
            raise ValueError("evidence and saved report require independent raw pins")
        raw=pinned_bytes(args.assertion,args.input_sha256,MAX_INPUT)
        schema=pinned_bytes(ASSERTION_SCHEMA,args.schema_sha256,MAX_INPUT)
        evidence_schema=pinned_bytes(EVIDENCE_SCHEMA,args.evidence_schema_sha256,MAX_INPUT)
        evidence=None if args.evidence is None else pinned_bytes(args.evidence,args.evidence_sha256,MAX_INPUT)
        report=verify(raw,schema,evidence,evidence_schema)
        if report["status"]!=args.expect_status:
            raise ValueError("actual matrix rank outcome differs from independent expectation")
        output=encoded(report)+b"\n"
        if args.compare_report is not None and pinned_bytes(args.compare_report,args.report_sha256,MAX_REPORT)!=output:
            raise ValueError("saved report differs from independently recomputed matrix rank result")
    except ValidationError:
        parser.error("matrix rank assertion or evidence schema validation failed")
    except (OSError,ValueError,TypeError,KeyError,RecursionError) as exc:
        parser.error(f"matrix rank check failed: {exc}")
    sys.stdout.buffer.write(output)
    return 0


if __name__=="__main__":
    raise SystemExit(main())
