"""Synthesize bounded exact rational rank evidence; release only independently verified certificates."""
import argparse
from fractions import Fraction
from pathlib import Path
import sys

from jsonschema import ValidationError

from axiom import matrix_rank
from axiom.exact import digest, encoded
from axiom.plan_receipt import pinned_bytes
from axiom.linear_synthesis import publish_evidence
from axiom.rational_check import wire

FORMAT="AXIOM-MATRIX-RANK-SYNTHESIS/0.1"
MAX_BITS=1024
MAX_OPERATIONS=8192
MAX_REPORT=128*1024


class Limit(ValueError):
    pass


class Budget:
    """Independent exact Fraction elimination budget, not the Bareiss checker."""
    def __init__(self):self.operations=0

    def tick(self):
        if self.operations>=MAX_OPERATIONS:
            raise Limit("elimination_operation_limit")
        self.operations+=1

    def bounded(self,x):
        if abs(x.numerator).bit_length()>MAX_BITS or x.denominator.bit_length()>MAX_BITS:
            raise Limit("elimination_bit_limit")
        return x

    def mul(self,a,b):
        self.tick()
        # Operands are bounded, so Fraction's temporary products are at most
        # twice the bit cap; all retained results checked immediately.
        return self.bounded(a*b)

    def sub(self,a,b):
        self.tick();return self.bounded(a-b)

    def div(self,a,b):
        self.tick();return self.bounded(a/b)


def pivot_indices(a,m,n,budget):
    """Forward elimination with original row identities preserved through swaps."""
    work=[list(row) for row in a];original=list(range(m));selected_rows=[];selected_cols=[];r=0
    for col in range(n):
        pivot=next((i for i in range(r,m) if work[i][col]),None)
        if pivot is None:continue
        work[r],work[pivot]=work[pivot],work[r]
        original[r],original[pivot]=original[pivot],original[r]
        selected_rows.append(original[r]);selected_cols.append(col)
        d=work[r][col]
        for i in range(r+1,m):
            if not work[i][col]:continue
            ratio=budget.div(work[i][col],d)
            for j in range(col+1,n):
                work[i][j]=budget.sub(work[i][j],budget.mul(ratio,work[r][j]))
            work[i][col]=Fraction(0)
        r+=1
        if r==m:break
    return sorted(selected_rows),selected_cols


def solve_factor(a,rows,cols,n,budget):
    """Solve B V = A[I,:] by exact Gauss-Jordan on the augmented matrix."""
    r=len(rows)
    if not r:return []
    work=[[a[i][j] for j in cols]+list(a[i]) for i in rows]
    for col in range(r):
        pivot=next((i for i in range(col,r) if work[i][col]),None)
        if pivot is None:
            raise ValueError("selected pivot minor is singular")
        work[col],work[pivot]=work[pivot],work[col]
        d=work[col][col]
        for j in range(col,r+n):work[col][j]=budget.div(work[col][j],d)
        for i in range(r):
            if i==col or not work[i][col]:continue
            ratio=work[i][col]
            for j in range(col+1,r+n):
                work[i][j]=budget.sub(work[i][j],budget.mul(ratio,work[col][j]))
            work[i][col]=Fraction(0)
    if any(work[i][j]!=int(i==j) for i in range(r) for j in range(r)):
        raise ValueError("exact factor solve invariant failed")
    return [row[r:] for row in work]


def literal(x):
    if abs(x.numerator)>matrix_rank.MAX_LITERAL or x.denominator>matrix_rank.MAX_LITERAL:
        raise Limit("factor_literal_limit")
    return wire(x)


def synthesize(raw,schema,evidence_schema):
    if not 0<len(evidence_schema)<=matrix_rank.MAX_INPUT:
        raise ValueError("rank synthesis evidence schema byte limit")
    doc,a,m,n=matrix_rank.prepare_assertion(raw,schema)
    budget=Budget()
    result={"format":FORMAT,"claim_id":doc["claim_id"],"field":"Q","shape":[m,n],"claimed_rank":doc["claimed_rank"],
            "assertion_sha256":digest(raw),"assertion_schema_sha256":digest(schema),"evidence_schema_sha256":digest(evidence_schema),
            "status":"INCONCLUSIVE","reason":None,"verified_rank":None,"rank_established":False,"claim_established":False,
            "evidence":None,"evidence_sha256":None,"verification_report":None,"verification_report_sha256":None,
            "scientific_truth_established":False,"producer_authenticated":False,"canonical_promotion_authorized":False,
            "numerical_conditioning_assessed":False,"solver_completeness_claimed":False}
    try:
        rows,cols=pivot_indices(a,m,n,budget);r=len(rows)
        u=[[literal(row[j]) for j in cols] for row in a]
        v=[[literal(x) for x in row] for row in solve_factor(a,rows,cols,n,budget)]
        evidence={"format":matrix_rank.EVIDENCE_FORMAT,"assertion_sha256":digest(raw),"rank":r,
                  "minor_rows":rows,"minor_columns":cols,"left_factor":u,"right_factor":v}
        evidence_raw=encoded(evidence)+b"\n"
        if len(evidence_raw)>matrix_rank.MAX_INPUT:
            raise Limit("evidence_byte_limit")
        actual=matrix_rank.verify(raw,schema,evidence_raw,evidence_schema)
        if actual["status"]=="INCONCLUSIVE":
            # Never release the candidate or any partially evaluated rank.
            result["reason"]="independent_verifier_inconclusive"
        else:
            expected="ACCEPTED" if r==doc["claimed_rank"] else "REJECTED"
            if (actual["status"]!=expected or actual["certificate_status"]!="CERTIFICATE_VALID" or actual["verified_rank"]!=r
                    or actual["rank_established"] is not True or actual["claim_established"]!=(expected=="ACCEPTED")
                    or actual["assertion_sha256"]!=digest(raw) or actual["assertion_schema_sha256"]!=digest(schema)
                    or actual["evidence_sha256"]!=digest(evidence_raw) or actual["evidence_schema_sha256"]!=digest(evidence_schema)
                    or actual["scientific_truth_established"] is not False or actual["canonical_promotion_authorized"] is not False
                    or actual["producer_authenticated"] is not False):
                raise ValueError("independent rank verifier binding invariant failed")
            result.update(status=expected,verified_rank=r,rank_established=True,claim_established=expected=="ACCEPTED",
                          evidence=evidence,evidence_sha256=digest(evidence_raw),verification_report=actual,
                          verification_report_sha256=digest(encoded(actual)+b"\n"))
    except Limit as exc:
        result["reason"]=str(exc)
    result["elimination_operations"]=budget.operations
    if len(encoded(result))+1>MAX_REPORT:
        result.update(status="INCONCLUSIVE",reason="report_limit",verified_rank=None,rank_established=False,claim_established=False,
                      evidence=None,evidence_sha256=None,verification_report=None,verification_report_sha256=None)
    return result


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assertion",type=Path)
    parser.add_argument("--input-sha256",required=True)
    parser.add_argument("--schema-sha256",required=True)
    parser.add_argument("--evidence-schema-sha256",required=True)
    parser.add_argument("--expect-status",required=True,choices=("ACCEPTED","REJECTED","INCONCLUSIVE"))
    parser.add_argument("--evidence-output",type=Path,help="publish complete independently verified evidence only; never overwrite")
    parser.add_argument("--compare-report",type=Path)
    parser.add_argument("--report-sha256")
    args=parser.parse_args(argv)
    try:
        if (args.compare_report is None)!=(args.report_sha256 is None):
            raise ValueError("saved report requires independent raw digest")
        raw=pinned_bytes(args.assertion,args.input_sha256,matrix_rank.MAX_INPUT)
        schema=pinned_bytes(matrix_rank.ASSERTION_SCHEMA,args.schema_sha256,matrix_rank.MAX_INPUT)
        evidence_schema=pinned_bytes(matrix_rank.EVIDENCE_SCHEMA,args.evidence_schema_sha256,matrix_rank.MAX_INPUT)
        report=synthesize(raw,schema,evidence_schema)
        if report["status"]!=args.expect_status:
            raise ValueError("rank synthesis outcome differs from independent expectation")
        output=encoded(report)+b"\n"
        if len(output)>MAX_REPORT:
            raise ValueError("rank synthesis report exceeds byte limit")
        if args.compare_report is not None and pinned_bytes(args.compare_report,args.report_sha256,MAX_REPORT)!=output:
            raise ValueError("saved rank synthesis report differs from independently recomputed bytes")
        if args.evidence_output is not None and report["evidence"] is not None:
            publish_evidence(args.evidence_output,encoded(report["evidence"])+b"\n")
    except ValidationError:
        parser.error("rank synthesis assertion or evidence schema validation failed")
    except (OSError,ValueError,TypeError,KeyError,RecursionError) as exc:
        parser.error(f"rank synthesis failed: {exc}")
    sys.stdout.buffer.write(output)
    return 0


if __name__=="__main__":
    raise SystemExit(main())
