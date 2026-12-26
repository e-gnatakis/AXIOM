"""Verify explicit bounded rational linear-system claims with exact evidence."""
import argparse
from fractions import Fraction
from pathlib import Path
import re
import sys

from jsonschema import Draft202012Validator, ValidationError

from axiom import matrix_rank
from axiom.exact import digest, encoded
from axiom.exact_cli import load_json
from axiom.plan_receipt import pinned_bytes
from axiom.rational_check import wire
from axiom.validate import SCHEMA_PATH

FORMAT="AXIOM-LINEAR-SYSTEM/0.1"
EVIDENCE_FORMAT="AXIOM-LINEAR-SYSTEM-EVIDENCE/0.1"
RESULT_FORMAT="AXIOM-LINEAR-SYSTEM-RESULT/0.1"
ASSERTION_SCHEMA=SCHEMA_PATH.with_name("linear-system-0.1.schema.json")
EVIDENCE_SCHEMA=SCHEMA_PATH.with_name("linear-system-evidence-0.1.schema.json")
MAX_INPUT=64*1024
MAX_REPORT=64*1024
CLAIMS=("CONSISTENT","INCONSISTENT","UNIQUE")
KINDS=("particular_solution","inconsistency_dual","two_distinct_solutions","unique_solution")


def vector(values,length):
    return matrix_rank.parse_matrix([values],1,length)[0]


def prepare_assertion(raw,schema):
    if not 0<len(raw)<=MAX_INPUT or not 0<len(schema)<=MAX_INPUT:
        raise ValueError("linear system assertion/schema byte limit")
    doc=load_json(raw);Draft202012Validator(load_json(schema)).validate(doc)
    if (doc["format"]!=FORMAT or doc["field"]!="Q" or doc["claim"] not in CLAIMS
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,159}",doc["claim_id"])):
        raise ValueError("invalid linear system claim identity")
    m=len(doc["matrix"]);n=len(doc["matrix"][0])
    if not 1<=m<=matrix_rank.MAX_DIMENSION or not 1<=n<=matrix_rank.MAX_DIMENSION:
        raise ValueError("linear system dimensions out of scope")
    a=matrix_rank.parse_matrix(doc["matrix"],m,n);b=vector(doc["rhs"],m)
    return doc,a,b,m,n


def rank_assertion(raw,doc,m,n,rank_schema):
    """Deterministic derived full-column-rank assertion, not a proof."""
    if m<n:
        raise ValueError("full column rank requires at least as many rows as columns")
    result=encoded({"format":matrix_rank.FORMAT,"claim_id":"linear-system-full-column-rank-"+digest(raw),
                    "field":"Q","matrix":doc["matrix"],"claimed_rank":n})+b"\n"
    matrix_rank.prepare_assertion(result,rank_schema)
    return result


def derive_rank_assertion(raw,schema,rank_schema):
    doc,_,_,m,n=prepare_assertion(raw,schema)
    return rank_assertion(raw,doc,m,n,rank_schema)


def prepare_evidence(raw,doc,m,n,evidence_raw,evidence_schema,rank_schema,rank_evidence_schema):
    if not 0<len(evidence_raw)<=MAX_INPUT:
        raise ValueError("linear system evidence byte limit")
    evidence=load_json(evidence_raw);Draft202012Validator(load_json(evidence_schema)).validate(evidence)
    if evidence["format"]!=EVIDENCE_FORMAT or evidence["assertion_sha256"]!=digest(raw) or evidence["kind"] not in KINDS:
        raise ValueError("linear system evidence assertion identity mismatch")
    kind=evidence["kind"]
    point=vector(evidence["solution"],n) if kind!="inconsistency_dual" else None
    other=vector(evidence["other_solution"],n) if kind=="two_distinct_solutions" else None
    dual=vector(evidence["dual"],m) if kind=="inconsistency_dual" else None
    rank_raw,rank_evidence_raw=None,None
    if kind=="unique_solution":
        rank_raw=rank_assertion(raw,doc,m,n,rank_schema)
        rank_evidence_raw=encoded(evidence["rank_evidence"])+b"\n"
        # Structural preflight of the entire nested evidence, even if the
        # supplied particular solution later fails. No backend execution here.
        matrix_rank.prepare_evidence(rank_evidence_raw,rank_evidence_schema,rank_raw,m,n)
    return kind,point,other,dual,rank_raw,rank_evidence_raw


def dot(a,b,budget):
    result=Fraction(0)
    for x,y in zip(a,b):
        result=budget.rational_add(result,budget.rational_mul(x,y))
    return result


def matvec(a,x,budget):
    return tuple(dot(row,x,budget) for row in a)


def values(x):return [wire(v) for v in x]


def decision(claim,fact):
    if fact=="INCONSISTENT":return "ACCEPTED" if claim=="INCONSISTENT" else "REJECTED"
    if claim=="INCONSISTENT":return "REJECTED"
    if claim=="CONSISTENT":return "ACCEPTED"
    if fact=="UNIQUE":return "ACCEPTED"
    if fact=="MULTIPLE_SOLUTIONS":return "REJECTED"
    return "INCONCLUSIVE"  # particular solution does not establish uniqueness


def verify(raw,schema,evidence_raw,evidence_schema,rank_schema,rank_evidence_schema):
    if any(not 0<len(blob)<=MAX_INPUT for blob in (evidence_schema,rank_schema,rank_evidence_schema)):
        raise ValueError("linear system schema byte limit")
    doc,a,b,m,n=prepare_assertion(raw,schema)
    evidence=None if evidence_raw is None else prepare_evidence(raw,doc,m,n,evidence_raw,evidence_schema,rank_schema,rank_evidence_schema)
    result={"format":RESULT_FORMAT,"claim_id":doc["claim_id"],"field":"Q","shape":[m,n],"claim":doc["claim"],
            "assertion_sha256":digest(raw),"assertion_schema_sha256":digest(schema),
            "evidence_sha256":None if evidence_raw is None else digest(evidence_raw),"evidence_schema_sha256":digest(evidence_schema),
            "rank_schema_sha256":digest(rank_schema),"rank_evidence_schema_sha256":digest(rank_evidence_schema),
            "evidence_kind":None if evidence is None else evidence[0],"status":"INCONCLUSIVE",
            "evidence_status":"NO_EVIDENCE" if evidence is None else "INVALID_EVIDENCE",
            "reason":"no_evidence" if evidence is None else None,"established_fact":None,"witness":None,
            "derived_rank_assertion_sha256":None,"nested_rank_evidence_sha256":None,"rank_verifier_status":None,
            "rank_decision_status":None,"rank_report_sha256":None,"claim_established":False,
            "scientific_truth_established":False,"producer_authenticated":False,"canonical_promotion_authorized":False,
            "numerical_conditioning_assessed":False,"full_solution_family_established":False,"solver_completeness_claimed":False}
    budget=matrix_rank.Budget()
    if evidence is not None:
        kind,point,other,dual,rank_raw,rank_evidence_raw=evidence
        fact,witness=None,None
        if rank_raw is not None:
            result.update(derived_rank_assertion_sha256=digest(rank_raw),nested_rank_evidence_sha256=digest(rank_evidence_raw))
        try:
            if kind=="inconsistency_dual":
                ya=tuple(dot(col,dual,budget) for col in zip(*a));yb=dot(b,dual,budget)
                if any(ya) or not yb:
                    result["reason"]="dual_does_not_establish_inconsistency"
                else:
                    fact="INCONSISTENT";witness={"dual":values(dual),"dual_matrix_product":values(ya),"dual_rhs_product":wire(yb)}
            else:
                ax=matvec(a,point,budget)
                if ax!=b:
                    result["reason"]="particular_solution_does_not_satisfy_system"
                elif kind=="particular_solution":
                    fact="CONSISTENT";witness={"solution":values(point),"matrix_product":values(ax)}
                elif kind=="two_distinct_solutions":
                    other_ax=matvec(a,other,budget)
                    if point==other or other_ax!=b:
                        result["reason"]="second_solution_not_distinct_or_not_satisfying"
                    else:
                        fact="MULTIPLE_SOLUTIONS";witness={"solution":values(point),"matrix_product":values(ax),
                                                          "other_solution":values(other),"other_matrix_product":values(other_ax)}
                else:
                    rank_report=matrix_rank.verify(rank_raw,rank_schema,rank_evidence_raw,rank_evidence_schema)
                    result.update(rank_verifier_status=rank_report["certificate_status"],rank_decision_status=rank_report["status"],
                                  rank_report_sha256=digest(encoded(rank_report)+b"\n"))
                    if (rank_report["assertion_sha256"]!=digest(rank_raw) or rank_report["assertion_schema_sha256"]!=digest(rank_schema)
                            or rank_report["evidence_sha256"]!=digest(rank_evidence_raw) or rank_report["evidence_schema_sha256"]!=digest(rank_evidence_schema)
                            or rank_report["field"]!="Q" or rank_report["shape"]!=[m,n] or rank_report["claimed_rank"]!=n
                            or rank_report["producer_authenticated"] is not False or rank_report["scientific_truth_established"] is not False
                            or rank_report["canonical_promotion_authorized"] is not False):
                        raise ValueError("independent rank report binding invariant failed")
                    if rank_report["status"] not in ("ACCEPTED","REJECTED","INCONCLUSIVE"):
                        raise ValueError("unexpected independent rank decision")
                    if rank_report["status"]!="ACCEPTED":
                        result["reason"]="full_column_rank_not_verified"
                        if rank_report["certificate_status"]=="RESOURCE_LIMIT":result["evidence_status"]="RESOURCE_LIMIT"
                    elif (rank_report["certificate_status"]!="CERTIFICATE_VALID" or rank_report["verified_rank"]!=n
                            or rank_report["rank_established"] is not True or rank_report["claim_established"] is not True):
                        raise ValueError("independent full column rank invariant failed")
                    else:
                        fact="UNIQUE";witness={"solution":values(point),"matrix_product":values(ax),"full_column_rank":n}
            if fact is not None:
                status=decision(doc["claim"],fact)
                result.update(status=status,evidence_status="VALID",established_fact=fact,witness=witness,
                              claim_established=status=="ACCEPTED",reason="particular_solution_does_not_establish_uniqueness" if status=="INCONCLUSIVE" else None)
        except matrix_rank.ResourceLimit as exc:
            result.update(evidence_status="RESOURCE_LIMIT",reason=str(exc))
    result["direct_arithmetic_operations"]=budget.operations
    if len(encoded(result))+1>MAX_REPORT:
        raise ValueError("linear system report byte limit")
    return result


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    subs=parser.add_subparsers(dest="command",required=True)
    for command in ("verify","rank-assertion"):
        p=subs.add_parser(command);p.add_argument("assertion",type=Path);p.add_argument("--input-sha256",required=True)
        p.add_argument("--schema-sha256",required=True);p.add_argument("--rank-schema-sha256",required=True)
        if command=="verify":
            p.add_argument("--evidence",type=Path);p.add_argument("--evidence-sha256");p.add_argument("--evidence-schema-sha256",required=True)
            p.add_argument("--rank-evidence-schema-sha256",required=True)
            p.add_argument("--expect-status",required=True,choices=("ACCEPTED","REJECTED","INCONCLUSIVE"))
            p.add_argument("--compare-report",type=Path);p.add_argument("--report-sha256")
    args=parser.parse_args(argv)
    try:
        raw=pinned_bytes(args.assertion,args.input_sha256,MAX_INPUT);schema=pinned_bytes(ASSERTION_SCHEMA,args.schema_sha256,MAX_INPUT)
        rank_schema=pinned_bytes(matrix_rank.ASSERTION_SCHEMA,args.rank_schema_sha256,MAX_INPUT)
        if args.command=="rank-assertion":
            output=derive_rank_assertion(raw,schema,rank_schema)
        else:
            if (args.evidence is None)!=(args.evidence_sha256 is None) or (args.compare_report is None)!=(args.report_sha256 is None):
                raise ValueError("evidence and saved report require independent raw pins")
            evidence_schema=pinned_bytes(EVIDENCE_SCHEMA,args.evidence_schema_sha256,MAX_INPUT)
            rank_evidence_schema=pinned_bytes(matrix_rank.EVIDENCE_SCHEMA,args.rank_evidence_schema_sha256,MAX_INPUT)
            evidence=None if args.evidence is None else pinned_bytes(args.evidence,args.evidence_sha256,MAX_INPUT)
            report=verify(raw,schema,evidence,evidence_schema,rank_schema,rank_evidence_schema)
            if report["status"]!=args.expect_status:
                raise ValueError("linear system decision differs from independent expectation")
            output=encoded(report)+b"\n"
            if args.compare_report is not None and pinned_bytes(args.compare_report,args.report_sha256,MAX_REPORT)!=output:
                raise ValueError("saved report differs from independently recomputed linear system result")
    except ValidationError:
        parser.error("linear system assertion or evidence schema validation failed")
    except (OSError,ValueError,TypeError,KeyError,RecursionError) as exc:
        parser.error(f"linear system check failed: {exc}")
    sys.stdout.buffer.write(output)
    return 0


if __name__=="__main__":
    raise SystemExit(main())
