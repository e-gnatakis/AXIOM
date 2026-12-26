"""Synthesize a complete bounded rational affine solution family and independently verify it."""
import argparse
from fractions import Fraction
from pathlib import Path
import sys

from jsonschema import ValidationError

from axiom import affine_basis,linear_system,matrix_rank,rank_synthesis,system_synthesis
from axiom.exact import digest,encoded
from axiom.exact_cli import load_json
from axiom.plan_receipt import pinned_bytes
from axiom.linear_synthesis import publish_evidence

FORMAT="AXIOM-AFFINE-BASIS-SYNTHESIS/0.1"
MAX_REPORT=256*1024
FAMILY_STATUSES=("BASIS_VERIFIED","INCONSISTENT_VERIFIED","INCONCLUSIVE")
SOURCE_STATUSES=("ACCEPTED","REJECTED","INCONCLUSIVE")
ARTIFACT_FIELDS=("basis_assertion","basis_assertion_sha256","basis_evidence","basis_evidence_sha256",
                 "basis_verification_report","basis_verification_report_sha256","inconsistency_evidence",
                 "inconsistency_evidence_sha256","inconsistency_verification_report","inconsistency_verification_report_sha256")


def canonical(obj):return encoded(obj)+b"\n"


def solve_basis(work,pivots,n,budget):
    """Free values zero for x0; one exact nullspace direction per free coordinate."""
    free=[j for j in range(n) if j not in pivots]
    point=[Fraction(0)]*n
    for i,col in enumerate(pivots):point[col]=work[i][n]
    N=[[Fraction(0) for _ in free] for _ in range(n)]
    for j,col in enumerate(free):
        N[col][j]=Fraction(1)
        for i,pivot in enumerate(pivots):N[pivot][j]=budget.sub(Fraction(0),work[i][col])
    return point,N


def source_decision(claim,k):
    fact="UNIQUE" if k==0 else "MULTIPLE_SOLUTIONS"
    return "ACCEPTED" if claim=="CONSISTENT" or claim=="UNIQUE" and k==0 else "REJECTED",fact


def verified_rank_evidence(ar,which,expected,affine_schema,rank_schema,rank_evidence_schema,result):
    rr=affine_basis.derive_rank_assertion(ar,affine_schema,which,rank_schema)
    actual=rank_synthesis.synthesize(rr,rank_schema,rank_evidence_schema);low=which.lower()
    result["rank_"+low+"_synthesis_status"]=actual["status"];result["rank_"+low+"_synthesis_reason"]=actual["reason"]
    if actual["status"]!="ACCEPTED":return None
    if (actual["verified_rank"]!=expected or actual["rank_established"] is not True or actual["claim_established"] is not True
            or actual["assertion_sha256"]!=digest(rr) or actual["assertion_schema_sha256"]!=digest(rank_schema)
            or actual["evidence_schema_sha256"]!=digest(rank_evidence_schema) or actual["evidence"] is None
            or actual["evidence_sha256"]!=digest(canonical(actual["evidence"])) or actual["verification_report"] is None
            or actual["verification_report_sha256"]!=digest(canonical(actual["verification_report"]))
            or actual["verification_report"]["certificate_status"]!="CERTIFICATE_VALID" or actual["verification_report"]["status"]!="ACCEPTED"
            or actual["verification_report"]["verified_rank"]!=expected or actual["verification_report"]["assertion_sha256"]!=digest(rr)
            or actual["verification_report"]["evidence_sha256"]!=actual["evidence_sha256"]
            or actual["scientific_truth_established"] is not False or actual["producer_authenticated"] is not False
            or actual["canonical_promotion_authorized"] is not False):
        raise ValueError("affine synthesis independent rank evidence binding invariant failed")
    return actual["evidence"]


def inconsistency(raw,schema,evidence_schema,rank_schema,rank_evidence_schema,doc,conflict,n,result):
    candidate={"format":linear_system.EVIDENCE_FORMAT,"assertion_sha256":digest(raw),"kind":"inconsistency_dual",
               "dual":[system_synthesis.literal(x) for x in conflict[n+1:]]}
    er=canonical(candidate)
    if len(er)>linear_system.MAX_INPUT:raise rank_synthesis.Limit("evidence_byte_limit")
    actual=linear_system.verify(raw,schema,er,evidence_schema,rank_schema,rank_evidence_schema)
    expected="ACCEPTED" if doc["claim"]=="INCONSISTENT" else "REJECTED"
    if actual["status"]=="INCONCLUSIVE":
        result["reason"]="independent_inconsistency_verifier_inconclusive";return
    if (actual["status"]!=expected or actual["established_fact"]!="INCONSISTENT" or actual["evidence_status"]!="VALID"
            or actual["claim"]!=doc["claim"] or actual["claim_id"]!=doc["claim_id"] or actual["field"]!="Q"
            or actual["shape"]!=[len(doc["matrix"]),n] or actual["evidence_kind"]!="inconsistency_dual" or actual["claim_established"]!=(expected=="ACCEPTED")
            or actual["assertion_sha256"]!=digest(raw) or actual["assertion_schema_sha256"]!=digest(schema)
            or actual["evidence_sha256"]!=digest(er) or actual["evidence_schema_sha256"]!=digest(evidence_schema)
            or actual["rank_schema_sha256"]!=digest(rank_schema) or actual["rank_evidence_schema_sha256"]!=digest(rank_evidence_schema)
            or actual["scientific_truth_established"] is not False or actual["producer_authenticated"] is not False
            or actual["canonical_promotion_authorized"] is not False or actual["full_solution_family_established"] is not False):
        raise ValueError("affine synthesis independent inconsistency binding invariant failed")
    result.update(status="INCONSISTENT_VERIFIED",source_claim_status=expected,source_claim_established=expected=="ACCEPTED",
                  established_system_fact="INCONSISTENT",basis_applicable=False,
                  inconsistency_evidence=candidate,inconsistency_evidence_sha256=digest(er),inconsistency_verification_report=actual,
                  inconsistency_verification_report_sha256=digest(canonical(actual)))


def basis(raw,doc,point,N,n,affine_schema,affine_evidence_schema,rank_schema,rank_evidence_schema,result):
    k=len(N[0]);candidate={"format":affine_basis.FORMAT,"claim_id":"generated-affine-basis-"+digest(raw),"field":"Q",
                          "matrix":doc["matrix"],"rhs":doc["rhs"],"particular":[system_synthesis.literal(x) for x in point],
                          "nullspace_basis":[[system_synthesis.literal(x) for x in row] for row in N]}
    ar=canonical(candidate)
    if len(ar)>affine_basis.MAX_INPUT:raise rank_synthesis.Limit("basis_assertion_byte_limit")
    A=verified_rank_evidence(ar,"A",n-k,affine_schema,rank_schema,rank_evidence_schema,result)
    if A is None:result["reason"]="independent_rank_a_synthesis_not_verified";return
    B=None
    if k:
        B=verified_rank_evidence(ar,"N",k,affine_schema,rank_schema,rank_evidence_schema,result)
        if B is None:result["reason"]="independent_rank_n_synthesis_not_verified";return
    ev={"format":affine_basis.EVIDENCE_FORMAT,"assertion_sha256":digest(ar),"rank_a_evidence":A,"rank_n_evidence":B};er=canonical(ev)
    if len(er)>affine_basis.MAX_INPUT:raise rank_synthesis.Limit("basis_evidence_byte_limit")
    actual=affine_basis.verify(ar,affine_schema,er,affine_evidence_schema,rank_schema,rank_evidence_schema)
    if actual["status"]!="ACCEPTED":result["reason"]="independent_basis_verifier_not_accepted";return
    if (actual["full_solution_family_established"] is not True or actual["basis_claim_established"] is not True
            or actual["basis_columns"]!=k or actual["shape"]!=[len(doc["matrix"]),n] or actual["field"]!="Q"
            or actual["claim_id"]!=candidate["claim_id"] or actual["direct_status"]!="PASS" or actual["rank_a"]["decision_status"]!="ACCEPTED"
            or (k==0 and actual["rank_n"]["state"]!="EMPTY_BASIS") or (k>0 and actual["rank_n"]["decision_status"]!="ACCEPTED")
            or actual["assertion_sha256"]!=digest(ar) or actual["assertion_schema_sha256"]!=digest(affine_schema)
            or actual["evidence_sha256"]!=digest(er) or actual["evidence_schema_sha256"]!=digest(affine_evidence_schema)
            or actual["rank_schema_sha256"]!=digest(rank_schema) or actual["rank_evidence_schema_sha256"]!=digest(rank_evidence_schema)
            or actual["scientific_truth_established"] is not False or actual["producer_authenticated"] is not False
            or actual["canonical_promotion_authorized"] is not False):
        raise ValueError("affine synthesis independent family verification binding invariant failed")
    expected,fact=source_decision(doc["claim"],k)
    result.update(status="BASIS_VERIFIED",source_claim_status=expected,source_claim_established=expected=="ACCEPTED",
                  established_system_fact=fact,basis_applicable=True,full_solution_family_established=True,
                  basis_assertion=candidate,basis_assertion_sha256=digest(ar),basis_evidence=ev,basis_evidence_sha256=digest(er),
                  basis_verification_report=actual,basis_verification_report_sha256=digest(canonical(actual)))


def synthesize(raw,schema,evidence_schema,affine_schema,affine_evidence_schema,rank_schema,rank_evidence_schema):
    if any(not 0<len(blob)<=linear_system.MAX_INPUT for blob in (evidence_schema,affine_schema,affine_evidence_schema,rank_schema,rank_evidence_schema)):
        raise ValueError("affine synthesis schema byte limit")
    doc,a,b,m,n=linear_system.prepare_assertion(raw,schema);budget=rank_synthesis.Budget()
    result={"format":FORMAT,"source_claim_id":doc["claim_id"],"field":"Q","shape":[m,n],"source_claim":doc["claim"],
            "source_sha256":digest(raw),"source_schema_sha256":digest(schema),"system_evidence_schema_sha256":digest(evidence_schema),
            "basis_schema_sha256":digest(affine_schema),"basis_evidence_schema_sha256":digest(affine_evidence_schema),
            "rank_schema_sha256":digest(rank_schema),"rank_evidence_schema_sha256":digest(rank_evidence_schema),
            "status":"INCONCLUSIVE","reason":None,"source_claim_status":"INCONCLUSIVE","source_claim_established":False,
            "established_system_fact":None,"basis_applicable":None,"full_solution_family_established":False,
            **{name:None for name in ARTIFACT_FIELDS},"rank_a_synthesis_status":None,"rank_a_synthesis_reason":None,
            "rank_n_synthesis_status":None,"rank_n_synthesis_reason":None,"scientific_truth_established":False,
            "producer_authenticated":False,"canonical_promotion_authorized":False,"numerical_conditioning_assessed":False,
            "solver_completeness_claimed":False}
    try:
        work,pivots=system_synthesis.reduce_augmented(a,b,m,n,budget)
        conflict=next((row for row in work if not any(row[:n]) and row[n]),None)
        if conflict is not None:
            inconsistency(raw,schema,evidence_schema,rank_schema,rank_evidence_schema,doc,conflict,n,result)
        else:
            x,N=solve_basis(work,pivots,n,budget)
            basis(raw,doc,x,N,n,affine_schema,affine_evidence_schema,rank_schema,rank_evidence_schema,result)
    except rank_synthesis.Limit as exc:result["reason"]=str(exc)
    result["elimination_operations"]=budget.operations
    if len(canonical(result))>MAX_REPORT:
        result.update(status="INCONCLUSIVE",reason="report_limit",source_claim_status="INCONCLUSIVE",source_claim_established=False,
                      established_system_fact=None,basis_applicable=None,full_solution_family_established=False,**{name:None for name in ARTIFACT_FIELDS})
    return result


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("source",type=Path);parser.add_argument("--input-sha256",required=True)
    parser.add_argument("--schema-sha256",required=True);parser.add_argument("--system-evidence-schema-sha256",required=True)
    parser.add_argument("--basis-schema-sha256",required=True);parser.add_argument("--basis-evidence-schema-sha256",required=True)
    parser.add_argument("--rank-schema-sha256",required=True);parser.add_argument("--rank-evidence-schema-sha256",required=True)
    parser.add_argument("--expect-status",required=True,choices=FAMILY_STATUSES);parser.add_argument("--expect-source-status",required=True,choices=SOURCE_STATUSES)
    parser.add_argument("--bundle-output",type=Path,help="atomically publish one complete decisive report; never overwrite")
    parser.add_argument("--compare-report",type=Path);parser.add_argument("--report-sha256")
    args=parser.parse_args(argv)
    try:
        if (args.compare_report is None)!=(args.report_sha256 is None):raise ValueError("saved report requires independent raw digest")
        raw=pinned_bytes(args.source,args.input_sha256,linear_system.MAX_INPUT)
        schemas=[pinned_bytes(path,pin,linear_system.MAX_INPUT) for path,pin in ((linear_system.ASSERTION_SCHEMA,args.schema_sha256),
            (linear_system.EVIDENCE_SCHEMA,args.system_evidence_schema_sha256),(affine_basis.ASSERTION_SCHEMA,args.basis_schema_sha256),
            (affine_basis.EVIDENCE_SCHEMA,args.basis_evidence_schema_sha256),(matrix_rank.ASSERTION_SCHEMA,args.rank_schema_sha256),
            (matrix_rank.EVIDENCE_SCHEMA,args.rank_evidence_schema_sha256))]
        report=synthesize(raw,*schemas)
        if report["status"]!=args.expect_status or report["source_claim_status"]!=args.expect_source_status:
            raise ValueError("affine synthesis outcome or original source claim disposition differs from independent expectation")
        output=canonical(report)
        if len(output)>MAX_REPORT:raise ValueError("affine synthesis report exceeds byte limit")
        if args.compare_report is not None and pinned_bytes(args.compare_report,args.report_sha256,MAX_REPORT)!=output:
            raise ValueError("saved report differs from independently recomputed affine synthesis result")
        if args.bundle_output is not None and report["status"]!="INCONCLUSIVE":publish_evidence(args.bundle_output,output)
    except ValidationError:parser.error("affine synthesis source or evidence schema validation failed")
    except (OSError,ValueError,TypeError,KeyError,RecursionError) as exc:parser.error(f"affine synthesis failed: {exc}")
    sys.stdout.buffer.write(output);return 0


if __name__=="__main__":raise SystemExit(main())
