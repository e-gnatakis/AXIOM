"""Synthesize bounded exact rational linear-system evidence and independently verify it."""
import argparse
from fractions import Fraction
from pathlib import Path
import sys

from jsonschema import ValidationError

from axiom import linear_system,matrix_rank,rank_synthesis
from axiom.exact import digest,encoded
from axiom.plan_receipt import pinned_bytes
from axiom.linear_synthesis import publish_evidence

FORMAT="AXIOM-LINEAR-SYSTEM-SYNTHESIS/0.1"
MAX_REPORT=128*1024


def reduce_augmented(a,b,m,n,budget):
    """Exact RREF of [A|b|I_m], retaining the original row-operation transform."""
    work=[list(a[i])+[b[i]]+[Fraction(int(i==j)) for j in range(m)] for i in range(m)]
    width=n+1+m;pivots=[];r=0
    for col in range(n):
        pivot=next((i for i in range(r,m) if work[i][col]),None)
        if pivot is None:continue
        work[r],work[pivot]=work[pivot],work[r]
        d=work[r][col]
        for j in range(col,width):work[r][j]=budget.div(work[r][j],d)
        for i in range(m):
            if i==r or not work[i][col]:continue
            ratio=work[i][col]
            for j in range(col+1,width):
                work[i][j]=budget.sub(work[i][j],budget.mul(ratio,work[r][j]))
            work[i][col]=Fraction(0)
        pivots.append(col);r+=1
        if r==m:break
    return work,pivots


def literal(value):
    try:return rank_synthesis.literal(value)
    except rank_synthesis.Limit as exc:raise rank_synthesis.Limit("witness_literal_limit") from exc


def build_candidate(raw,doc,a,b,m,n,rank_schema,rank_evidence_schema,budget,result):
    work,pivots=reduce_augmented(a,b,m,n,budget)
    candidate={"format":linear_system.EVIDENCE_FORMAT,"assertion_sha256":digest(raw)}
    claim=doc["claim"]
    # The row transform is used only to propose the dual witness. The
    # independent system checker exercises y^T A and y^T b on original bytes.
    conflict=next((row for row in work if not any(row[:n]) and row[n]),None)
    if conflict is not None:
        candidate.update(kind="inconsistency_dual",dual=[literal(x) for x in conflict[n+1:]])
        return candidate,"ACCEPTED" if claim=="INCONSISTENT" else "REJECTED"
    point=[Fraction(0)]*n
    for i,col in enumerate(pivots):point[col]=work[i][n]
    candidate["solution"]=[literal(x) for x in point]
    if claim!="UNIQUE":
        candidate["kind"]="particular_solution"
        return candidate,"ACCEPTED" if claim=="CONSISTENT" else "REJECTED"
    if len(pivots)<n:
        free=next(j for j in range(n) if j not in pivots)
        other=point.copy();other[free]=Fraction(1)
        for i,col in enumerate(pivots):other[col]=budget.sub(point[col],work[i][free])
        candidate.update(kind="two_distinct_solutions",other_solution=[literal(x) for x in other])
        return candidate,"REJECTED"
    # Full-column elimination result is not proof of uniqueness. The existing
    # independent rank certificate synthesis and verification must both succeed.
    rank_raw=linear_system.rank_assertion(raw,doc,m,n,rank_schema)
    synthesized=rank_synthesis.synthesize(rank_raw,rank_schema,rank_evidence_schema)
    result["rank_synthesis_status"]=synthesized["status"]
    result["rank_synthesis_reason"]=synthesized["reason"]
    if synthesized["status"]=="INCONCLUSIVE":
        return None,None
    if (synthesized["status"]!="ACCEPTED" or synthesized["verified_rank"]!=n or synthesized["rank_established"] is not True
            or synthesized["claim_established"] is not True or synthesized["assertion_sha256"]!=digest(rank_raw)
            or synthesized["assertion_schema_sha256"]!=digest(rank_schema) or synthesized["evidence_schema_sha256"]!=digest(rank_evidence_schema)
            or synthesized["evidence"] is None or synthesized["evidence_sha256"]!=digest(encoded(synthesized["evidence"])+b"\n")
            or synthesized["scientific_truth_established"] is not False or synthesized["canonical_promotion_authorized"] is not False
            or synthesized["producer_authenticated"] is not False):
        raise ValueError("independent rank synthesis binding invariant failed")
    candidate.update(kind="unique_solution",rank_evidence=synthesized["evidence"])
    return candidate,"ACCEPTED"


def synthesize(raw,schema,evidence_schema,rank_schema,rank_evidence_schema):
    if any(not 0<len(blob)<=linear_system.MAX_INPUT for blob in (evidence_schema,rank_schema,rank_evidence_schema)):
        raise ValueError("linear system synthesis schema byte limit")
    doc,a,b,m,n=linear_system.prepare_assertion(raw,schema)
    budget=rank_synthesis.Budget()
    result={"format":FORMAT,"claim_id":doc["claim_id"],"field":"Q","shape":[m,n],"claim":doc["claim"],
            "assertion_sha256":digest(raw),"assertion_schema_sha256":digest(schema),"evidence_schema_sha256":digest(evidence_schema),
            "rank_schema_sha256":digest(rank_schema),"rank_evidence_schema_sha256":digest(rank_evidence_schema),
            "status":"INCONCLUSIVE","reason":None,"established_fact":None,"claim_established":False,
            "evidence":None,"evidence_sha256":None,"verification_report":None,"verification_report_sha256":None,
            "rank_synthesis_status":None,"rank_synthesis_reason":None,"scientific_truth_established":False,
            "producer_authenticated":False,"canonical_promotion_authorized":False,"numerical_conditioning_assessed":False,
            "full_solution_family_established":False,"solver_completeness_claimed":False}
    try:
        candidate,expected=build_candidate(raw,doc,a,b,m,n,rank_schema,rank_evidence_schema,budget,result)
        if candidate is None:
            result["reason"]="independent_rank_synthesis_inconclusive"
        else:
            evidence_raw=encoded(candidate)+b"\n"
            if len(evidence_raw)>linear_system.MAX_INPUT:
                raise rank_synthesis.Limit("evidence_byte_limit")
            actual=linear_system.verify(raw,schema,evidence_raw,evidence_schema,rank_schema,rank_evidence_schema)
            if actual["status"]=="INCONCLUSIVE":
                result["reason"]="independent_system_verifier_inconclusive"
            else:
                fact={"particular_solution":"CONSISTENT","inconsistency_dual":"INCONSISTENT",
                      "two_distinct_solutions":"MULTIPLE_SOLUTIONS","unique_solution":"UNIQUE"}[candidate["kind"]]
                if (actual["status"]!=expected or actual["evidence_status"]!="VALID" or actual["established_fact"]!=fact
                        or actual["field"]!="Q" or actual["shape"]!=[m,n] or actual["claim"]!=doc["claim"]
                        or actual["claim_established"]!=(expected=="ACCEPTED") or actual["evidence_kind"]!=candidate["kind"]
                        or actual["assertion_sha256"]!=digest(raw) or actual["assertion_schema_sha256"]!=digest(schema)
                        or actual["evidence_sha256"]!=digest(evidence_raw) or actual["evidence_schema_sha256"]!=digest(evidence_schema)
                        or actual["rank_schema_sha256"]!=digest(rank_schema) or actual["rank_evidence_schema_sha256"]!=digest(rank_evidence_schema)
                        or actual["scientific_truth_established"] is not False or actual["canonical_promotion_authorized"] is not False
                        or actual["producer_authenticated"] is not False or actual["full_solution_family_established"] is not False):
                    raise ValueError("independent system verification binding invariant failed")
                result.update(status=expected,established_fact=actual["established_fact"],claim_established=expected=="ACCEPTED",
                              evidence=candidate,evidence_sha256=digest(evidence_raw),verification_report=actual,
                              verification_report_sha256=digest(encoded(actual)+b"\n"))
    except rank_synthesis.Limit as exc:
        result["reason"]=str(exc)
    result["elimination_operations"]=budget.operations
    if len(encoded(result))+1>MAX_REPORT:
        result.update(status="INCONCLUSIVE",reason="report_limit",established_fact=None,claim_established=False,
                      evidence=None,evidence_sha256=None,verification_report=None,verification_report_sha256=None)
    return result


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assertion",type=Path);parser.add_argument("--input-sha256",required=True)
    parser.add_argument("--schema-sha256",required=True);parser.add_argument("--evidence-schema-sha256",required=True)
    parser.add_argument("--rank-schema-sha256",required=True);parser.add_argument("--rank-evidence-schema-sha256",required=True)
    parser.add_argument("--expect-status",required=True,choices=("ACCEPTED","REJECTED","INCONCLUSIVE"))
    parser.add_argument("--evidence-output",type=Path,help="publish complete independently verified evidence only; never overwrite")
    parser.add_argument("--compare-report",type=Path);parser.add_argument("--report-sha256")
    args=parser.parse_args(argv)
    try:
        if (args.compare_report is None)!=(args.report_sha256 is None):
            raise ValueError("saved report requires independent raw digest")
        raw=pinned_bytes(args.assertion,args.input_sha256,linear_system.MAX_INPUT)
        schema=pinned_bytes(linear_system.ASSERTION_SCHEMA,args.schema_sha256,linear_system.MAX_INPUT)
        evidence_schema=pinned_bytes(linear_system.EVIDENCE_SCHEMA,args.evidence_schema_sha256,linear_system.MAX_INPUT)
        rank_schema=pinned_bytes(matrix_rank.ASSERTION_SCHEMA,args.rank_schema_sha256,linear_system.MAX_INPUT)
        rank_evidence_schema=pinned_bytes(matrix_rank.EVIDENCE_SCHEMA,args.rank_evidence_schema_sha256,linear_system.MAX_INPUT)
        report=synthesize(raw,schema,evidence_schema,rank_schema,rank_evidence_schema)
        if report["status"]!=args.expect_status:
            raise ValueError("system synthesis decision differs from independent expectation")
        output=encoded(report)+b"\n"
        if len(output)>MAX_REPORT:raise ValueError("system synthesis report exceeds byte limit")
        if args.compare_report is not None and pinned_bytes(args.compare_report,args.report_sha256,MAX_REPORT)!=output:
            raise ValueError("saved system synthesis report differs from independently recomputed bytes")
        if args.evidence_output is not None and report["evidence"] is not None:
            publish_evidence(args.evidence_output,encoded(report["evidence"])+b"\n")
    except ValidationError:
        parser.error("system synthesis assertion or evidence schema validation failed")
    except (OSError,ValueError,TypeError,KeyError,RecursionError) as exc:
        parser.error(f"system synthesis failed: {exc}")
    sys.stdout.buffer.write(output)
    return 0


if __name__=="__main__":
    raise SystemExit(main())
