"""Verify a bounded exact rational affine solution family and independent nullspace basis."""
import argparse
from pathlib import Path
import re
import sys

from jsonschema import Draft202012Validator,ValidationError

from axiom import matrix_rank,linear_system
from axiom.exact import digest,encoded
from axiom.exact_cli import load_json
from axiom.plan_receipt import pinned_bytes
from axiom.rational_check import wire
from axiom.validate import SCHEMA_PATH

FORMAT="AXIOM-AFFINE-SOLUTION-BASIS/0.1"
EVIDENCE_FORMAT="AXIOM-AFFINE-SOLUTION-BASIS-EVIDENCE/0.1"
RESULT_FORMAT="AXIOM-AFFINE-SOLUTION-BASIS-RESULT/0.1"
ASSERTION_SCHEMA=SCHEMA_PATH.with_name("affine-solution-basis-0.1.schema.json")
EVIDENCE_SCHEMA=SCHEMA_PATH.with_name("affine-solution-basis-evidence-0.1.schema.json")
MAX_INPUT=64*1024
MAX_REPORT=64*1024


def prepare_assertion(raw,schema):
    if not 0<len(raw)<=MAX_INPUT or not 0<len(schema)<=MAX_INPUT:
        raise ValueError("affine basis assertion/schema byte limit")
    doc=load_json(raw);Draft202012Validator(load_json(schema)).validate(doc)
    if doc["format"]!=FORMAT or doc["field"]!="Q" or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,159}",doc["claim_id"]):
        raise ValueError("invalid affine basis claim identity")
    m=len(doc["matrix"]);n=len(doc["matrix"][0]);k=len(doc["nullspace_basis"][0])
    if not 1<=m<=matrix_rank.MAX_DIMENSION or not 1<=n<=matrix_rank.MAX_DIMENSION or not 0<=k<=n:
        raise ValueError("invalid matrix or basis dimensions")
    a=matrix_rank.parse_matrix(doc["matrix"],m,n)
    b=linear_system.vector(doc["rhs"],m);x=linear_system.vector(doc["particular"],n)
    N=matrix_rank.parse_matrix(doc["nullspace_basis"],n,k)
    return doc,a,b,x,N,m,n,k


def rank_assertion(raw,doc,m,n,k,which,rank_schema):
    if which=="A":
        if n-k>min(m,n):raise ValueError("required rank A exceeds matrix dimension bound")
        source=doc["matrix"];claimed=n-k
    elif which=="N":
        if k==0:raise ValueError("empty basis has no rank assertion to execute")
        source=doc["nullspace_basis"];claimed=k
    else:raise ValueError("unknown affine basis rank matrix")
    rank_raw=encoded({"format":matrix_rank.FORMAT,"claim_id":"affine-basis-rank-"+which+"-"+digest(raw),
                      "field":"Q","matrix":source,"claimed_rank":claimed})+b"\n"
    matrix_rank.prepare_assertion(rank_raw,rank_schema)
    return rank_raw


def derive_rank_assertion(raw,schema,which,rank_schema):
    doc,_,_,_,_,m,n,k=prepare_assertion(raw,schema)
    return rank_assertion(raw,doc,m,n,k,which,rank_schema)


def prepare_evidence(raw,doc,m,n,k,evidence_raw,evidence_schema,rank_schema,rank_evidence_schema):
    """Structural preflight every supplied rank certificate before direct or rank checks."""
    if not 0<len(evidence_raw)<=MAX_INPUT:raise ValueError("affine basis evidence byte limit")
    e=load_json(evidence_raw);Draft202012Validator(load_json(evidence_schema)).validate(e)
    if e["format"]!=EVIDENCE_FORMAT or e["assertion_sha256"]!=digest(raw):raise ValueError("affine basis evidence assertion binding mismatch")
    result={"A":None,"N":None}
    for key,height,width in (("A",m,n),("N",n,k)):
        candidate=e["rank_"+key.lower()+"_evidence"]
        if candidate is None:continue
        rr=rank_assertion(raw,doc,m,n,k,key,rank_schema);er=encoded(candidate)+b"\n"
        matrix_rank.prepare_evidence(er,rank_evidence_schema,rr,height,width)
        result[key]=(rr,er)
    return result


def rank_state(expected,prepared,empty=False):
    return {"expected_rank":expected,"state":"EMPTY_BASIS" if empty else "NOT_PROVIDED" if prepared is None else "NOT_RUN",
            "assertion_sha256":None if prepared is None else digest(prepared[0]),"evidence_sha256":None if prepared is None else digest(prepared[1]),
            "report_sha256":None,"decision_status":None,"verified_rank":None}


def verify_rank(prepared,rank_schema,rank_evidence_schema,expected,shape):
    rr,er=prepared;report=matrix_rank.verify(rr,rank_schema,er,rank_evidence_schema)
    if (report["assertion_sha256"]!=digest(rr) or report["assertion_schema_sha256"]!=digest(rank_schema)
            or report["evidence_sha256"]!=digest(er) or report["evidence_schema_sha256"]!=digest(rank_evidence_schema)
            or report["field"]!="Q" or report["shape"]!=shape or report["claimed_rank"]!=expected
            or report["producer_authenticated"] is not False or report["scientific_truth_established"] is not False
            or report["canonical_promotion_authorized"] is not False):
        raise ValueError("affine basis independent rank binding invariant failed")
    status=report["status"];certificate=report["certificate_status"];actual=report["verified_rank"]
    if certificate=="CERTIFICATE_VALID":
        if (type(actual) is not int or not 0<=actual<=min(shape) or report["rank_established"] is not True
                or status!=("ACCEPTED" if actual==expected else "REJECTED") or report["claim_established"]!=(actual==expected)):
            raise ValueError("affine basis independent rank decision invariant failed")
    elif (status!="INCONCLUSIVE" or certificate not in ("INVALID_EVIDENCE","RESOURCE_LIMIT") or actual is not None
          or report["rank_established"] is not False or report["claim_established"] is not False):
        raise ValueError("affine basis independent rank nonproof invariant failed")
    return {"expected_rank":expected,"state":certificate,"assertion_sha256":digest(rr),"evidence_sha256":digest(er),
            "report_sha256":digest(encoded(report)+b"\n"),"decision_status":status,"verified_rank":actual}


def verify(raw,schema,evidence_raw,evidence_schema,rank_schema,rank_evidence_schema):
    if any(not 0<len(blob)<=MAX_INPUT for blob in (evidence_schema,rank_schema,rank_evidence_schema)):
        raise ValueError("affine basis schema byte limit")
    doc,a,b,x,N,m,n,k=prepare_assertion(raw,schema)
    prepared={"A":None,"N":None} if evidence_raw is None else prepare_evidence(raw,doc,m,n,k,evidence_raw,evidence_schema,rank_schema,rank_evidence_schema)
    result={"format":RESULT_FORMAT,"claim_id":doc["claim_id"],"field":"Q","shape":[m,n],"basis_columns":k,
            "assertion_sha256":digest(raw),"assertion_schema_sha256":digest(schema),
            "evidence_sha256":None if evidence_raw is None else digest(evidence_raw),"evidence_schema_sha256":digest(evidence_schema),
            "rank_schema_sha256":digest(rank_schema),"rank_evidence_schema_sha256":digest(rank_evidence_schema),
            "status":"INCONCLUSIVE","reason":None,"direct_status":"NOT_RUN","particular_product":None,"direction_product":None,
            "rank_a":rank_state(n-k,prepared["A"]),"rank_n":rank_state(k,prepared["N"],empty=k==0),
            "refutation":None,"basis_claim_established":False,"full_solution_family_established":False,
            "scientific_truth_established":False,"producer_authenticated":False,"canonical_promotion_authorized":False,
            "numerical_conditioning_assessed":False,"solver_completeness_claimed":False}
    budget=matrix_rank.Budget()
    try:
        ax=linear_system.matvec(a,x,budget)
        result["particular_product"]=linear_system.values(ax)
        if ax!=b:
            i=next(i for i in range(m) if ax[i]!=b[i])
            result.update(status="REJECTED",reason="particular_does_not_satisfy_system",direct_status="FAIL",
                          refutation={"kind":"particular_residual","row":i,"actual":wire(ax[i]),"expected":wire(b[i])})
        else:
            an=tuple(tuple(linear_system.dot(row,col,budget) for col in zip(*N)) for row in a)
            result["direction_product"]=[linear_system.values(row) for row in an]
            nonzero=next(((i,j) for i in range(m) for j in range(k) if an[i][j]),None)
            if nonzero is not None:
                i,j=nonzero;result.update(status="REJECTED",reason="direction_not_in_nullspace",direct_status="FAIL",
                                          refutation={"kind":"nonnull_direction","row":i,"column":j,"value":wire(an[i][j])})
            else:
                result["direct_status"]="PASS"
                if n-k>min(m,n):
                    result.update(status="REJECTED",reason="required_rank_exceeds_dimension_bound",
                                  refutation={"kind":"dimension_bound","required_rank":n-k,"upper_bound":min(m,n)})
                else:
                    for key,expected,shape in (("A",n-k,[m,n]),("N",k,[n,k])):
                        if prepared[key] is not None:
                            result["rank_"+key.lower()]=verify_rank(prepared[key],rank_schema,rank_evidence_schema,expected,shape)
                    mismatch=next(((key,result["rank_"+key.lower()]) for key in ("A","N") if result["rank_"+key.lower()]["decision_status"]=="REJECTED"),None)
                    if mismatch is not None:
                        key,state=mismatch;result.update(status="REJECTED",reason="independently_verified_rank_differs",
                            refutation={"kind":"verified_rank_mismatch","matrix":key,"expected":state["expected_rank"],"actual":state["verified_rank"]})
                    elif result["rank_a"]["decision_status"]=="ACCEPTED" and (k==0 or result["rank_n"]["decision_status"]=="ACCEPTED"):
                        result.update(status="ACCEPTED",basis_claim_established=True,full_solution_family_established=True)
                    else:
                        result["reason"]="required_rank_evidence_not_verified"
    except matrix_rank.ResourceLimit as exc:
        # Direct arithmetic exhausted before a complete direct proof/refutation.
        result.update(direct_status="RESOURCE_LIMIT",reason=str(exc),particular_product=None,direction_product=None)
    result["direct_arithmetic_operations"]=budget.operations
    if len(encoded(result))+1>MAX_REPORT:raise ValueError("affine basis report byte limit")
    return result


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);subs=parser.add_subparsers(dest="command",required=True)
    for command in ("verify","rank-assertion"):
        p=subs.add_parser(command);p.add_argument("assertion",type=Path);p.add_argument("--input-sha256",required=True)
        p.add_argument("--schema-sha256",required=True);p.add_argument("--rank-schema-sha256",required=True)
        if command=="rank-assertion":p.add_argument("--matrix",choices=("A","N"),required=True)
        else:
            p.add_argument("--evidence",type=Path);p.add_argument("--evidence-sha256");p.add_argument("--evidence-schema-sha256",required=True)
            p.add_argument("--rank-evidence-schema-sha256",required=True);p.add_argument("--expect-status",required=True,choices=("ACCEPTED","REJECTED","INCONCLUSIVE"))
            p.add_argument("--compare-report",type=Path);p.add_argument("--report-sha256")
    args=parser.parse_args(argv)
    try:
        raw=pinned_bytes(args.assertion,args.input_sha256,MAX_INPUT);schema=pinned_bytes(ASSERTION_SCHEMA,args.schema_sha256,MAX_INPUT)
        rank_schema=pinned_bytes(matrix_rank.ASSERTION_SCHEMA,args.rank_schema_sha256,MAX_INPUT)
        if args.command=="rank-assertion":output=derive_rank_assertion(raw,schema,args.matrix,rank_schema)
        else:
            if (args.evidence is None)!=(args.evidence_sha256 is None) or (args.compare_report is None)!=(args.report_sha256 is None):
                raise ValueError("evidence and saved report require independent raw pins")
            es=pinned_bytes(EVIDENCE_SCHEMA,args.evidence_schema_sha256,MAX_INPUT);res=pinned_bytes(matrix_rank.EVIDENCE_SCHEMA,args.rank_evidence_schema_sha256,MAX_INPUT)
            ev=None if args.evidence is None else pinned_bytes(args.evidence,args.evidence_sha256,MAX_INPUT)
            report=verify(raw,schema,ev,es,rank_schema,res)
            if report["status"]!=args.expect_status:raise ValueError("affine basis decision differs from independent expectation")
            output=encoded(report)+b"\n"
            if args.compare_report is not None and pinned_bytes(args.compare_report,args.report_sha256,MAX_REPORT)!=output:
                raise ValueError("saved report differs from independently recomputed affine basis result")
    except ValidationError:parser.error("affine basis assertion or evidence schema validation failed")
    except (OSError,ValueError,TypeError,KeyError,RecursionError) as exc:parser.error(f"affine basis check failed: {exc}")
    sys.stdout.buffer.write(output);return 0


if __name__=="__main__":raise SystemExit(main())
