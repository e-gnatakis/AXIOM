"""Independently verify a decisive affine synthesis bundle against caller-pinned original source."""
import argparse
from pathlib import Path
import sys

from jsonschema import ValidationError

from axiom import affine_basis,linear_system,matrix_rank
from axiom.exact import digest,encoded
from axiom.exact_cli import load_json
from axiom.plan_receipt import pinned_bytes

BUNDLE_FORMAT="AXIOM-AFFINE-BASIS-SYNTHESIS/0.1"
FORMAT="AXIOM-AFFINE-BUNDLE-VERIFICATION/0.1"
MAX_BUNDLE=256*1024
MAX_REPORT=64*1024
# Literal input contract, no import of the synthesis implementation. These
# producer metadata fields are structurally checked, never replayed or trusted.
BASIS_FIELDS=("basis_assertion","basis_assertion_sha256","basis_evidence","basis_evidence_sha256",
              "basis_verification_report","basis_verification_report_sha256")
DUAL_FIELDS=("inconsistency_evidence","inconsistency_evidence_sha256","inconsistency_verification_report","inconsistency_verification_report_sha256")
FALSE_FLAGS=("scientific_truth_established","producer_authenticated","canonical_promotion_authorized","numerical_conditioning_assessed","solver_completeness_claimed")
FIELDS=set(BASIS_FIELDS+DUAL_FIELDS+FALSE_FLAGS+(
    "format","source_claim_id","field","shape","source_claim","source_sha256","source_schema_sha256","system_evidence_schema_sha256",
    "basis_schema_sha256","basis_evidence_schema_sha256","rank_schema_sha256","rank_evidence_schema_sha256","status","reason",
    "source_claim_status","source_claim_established","established_system_fact","basis_applicable","full_solution_family_established",
    "rank_a_synthesis_status","rank_a_synthesis_reason","rank_n_synthesis_status","rank_n_synthesis_reason","elimination_operations"))


def canonical(obj):return encoded(obj)+b"\n"


def artifact(bundle,name,limit):
    value=bundle[name]
    if not isinstance(value,dict):raise ValueError("decisive bundle artifact must be a complete object")
    raw=canonical(value)
    if not 0<len(raw)<=limit or bundle[name+"_sha256"]!=digest(raw):
        raise ValueError("decisive bundle artifact digest or size mismatch")
    return raw


def validate_bundle(raw,bundle_raw,source,schema,evidence_schema,basis_schema,basis_evidence_schema,rank_schema,rank_evidence_schema,m,n):
    if not 0<len(bundle_raw)<=MAX_BUNDLE:raise ValueError("affine bundle byte limit")
    d=load_json(bundle_raw)
    if not isinstance(d,dict) or set(d)!=FIELDS or d["format"]!=BUNDLE_FORMAT or canonical(d)!=bundle_raw:
        raise ValueError("invalid or noncanonical affine bundle structure")
    if d["status"] not in ("BASIS_VERIFIED","INCONSISTENT_VERIFIED"):
        raise ValueError("only decisive bundles can be verified; nonproof is not evidence")
    pins={"source_sha256":digest(raw),"source_schema_sha256":digest(schema),"system_evidence_schema_sha256":digest(evidence_schema),
          "basis_schema_sha256":digest(basis_schema),"basis_evidence_schema_sha256":digest(basis_evidence_schema),
          "rank_schema_sha256":digest(rank_schema),"rank_evidence_schema_sha256":digest(rank_evidence_schema)}
    if any(d[k]!=v for k,v in pins.items()):raise ValueError("affine bundle original source or schema binding mismatch")
    if (d["source_claim_id"]!=source["claim_id"] or d["source_claim"]!=source["claim"] or d["field"]!="Q"
            or type(d["shape"]) is not list or any(type(x) is not int for x in d["shape"]) or d["shape"]!=[m,n]):
        raise ValueError("affine bundle original claim identity mismatch")
    if d["source_claim_status"] not in ("ACCEPTED","REJECTED") or d["source_claim_established"] is not (d["source_claim_status"]=="ACCEPTED"):
        raise ValueError("affine bundle claimed source disposition invalid")
    if any(d[k] is not False for k in FALSE_FLAGS) or d["reason"] is not None:
        raise ValueError("affine bundle authority or decisive reason metadata invalid")
    # The operation count is untrusted historical producer metadata. Bound
    # its literal shape but never infer proof, effort or execution from it.
    if type(d["elimination_operations"]) is not int or not 0<=d["elimination_operations"]<=8192:
        raise ValueError("affine bundle producer metadata out of scope")
    return d,pins


def verify_basis(source,raw,d,basis_schema,basis_evidence_schema,rank_schema,rank_evidence_schema,m,n):
    if any(d[k] is not None for k in DUAL_FIELDS) or d["basis_applicable"] is not True or d["full_solution_family_established"] is not True:
        raise ValueError("mixed or incomplete decisive basis bundle")
    ar=artifact(d,"basis_assertion",affine_basis.MAX_INPUT);er=artifact(d,"basis_evidence",affine_basis.MAX_INPUT);saved=artifact(d,"basis_verification_report",affine_basis.MAX_REPORT)
    basis=d["basis_assertion"]
    # Literal identity is deliberately stronger than mathematical equivalence.
    # An unrelated valid proof, equivalent row-scaled equations, or proof
    # for another original claim cannot be substituted even if all repinned.
    if (basis.get("claim_id")!="generated-affine-basis-"+digest(raw) or basis.get("field")!="Q"
            or canonical(basis.get("matrix"))!=canonical(source["matrix"]) or canonical(basis.get("rhs"))!=canonical(source["rhs"])):
        raise ValueError("generated affine assertion differs from pinned original source")
    _,_,_,_,_,bm,bn,k=affine_basis.prepare_assertion(ar,basis_schema)
    if (bm,bn)!=(m,n):raise ValueError("generated basis dimensions differ from pinned source")
    if (d["rank_a_synthesis_status"]!="ACCEPTED" or d["rank_a_synthesis_reason"] is not None
            or d["rank_n_synthesis_status"]!=("ACCEPTED" if k else None) or d["rank_n_synthesis_reason"] is not None):
        raise ValueError("decisive basis producer metadata inconsistent with artifact shape")
    actual=affine_basis.verify(ar,basis_schema,er,basis_evidence_schema,rank_schema,rank_evidence_schema)
    if (actual["status"]!="ACCEPTED" or actual["full_solution_family_established"] is not True or actual["basis_claim_established"] is not True
            or actual["basis_columns"]!=k or actual["shape"]!=[m,n] or actual["field"]!="Q" or actual["direct_status"]!="PASS"
            or actual["rank_a"]["decision_status"]!="ACCEPTED" or (k and actual["rank_n"]["decision_status"]!="ACCEPTED")
            or (not k and actual["rank_n"]["state"]!="EMPTY_BASIS") or canonical(actual)!=saved):
        raise ValueError("saved affine proof differs from actual independent complete-family verification")
    fact="UNIQUE" if k==0 else "MULTIPLE_SOLUTIONS"
    disposition="ACCEPTED" if source["claim"]=="CONSISTENT" or source["claim"]=="UNIQUE" and k==0 else "REJECTED"
    return fact,disposition,k,{"basis_assertion_sha256":digest(ar),"basis_evidence_sha256":digest(er),"native_verification_report_sha256":digest(saved),"inconsistency_evidence_sha256":None}


def verify_dual(source,raw,d,schema,evidence_schema,rank_schema,rank_evidence_schema):
    if any(d[k] is not None for k in BASIS_FIELDS) or d["basis_applicable"] is not False or d["full_solution_family_established"] is not False:
        raise ValueError("mixed or incomplete decisive inconsistency bundle")
    if any(d[k] is not None for k in ("rank_a_synthesis_status","rank_a_synthesis_reason","rank_n_synthesis_status","rank_n_synthesis_reason")):
        raise ValueError("unexpected rank producer metadata in dual bundle")
    er=artifact(d,"inconsistency_evidence",linear_system.MAX_INPUT);saved=artifact(d,"inconsistency_verification_report",linear_system.MAX_REPORT)
    actual=linear_system.verify(raw,schema,er,evidence_schema,rank_schema,rank_evidence_schema)
    expected="ACCEPTED" if source["claim"]=="INCONSISTENT" else "REJECTED"
    if (actual["status"]!=expected or actual["established_fact"]!="INCONSISTENT" or actual["evidence_status"]!="VALID"
            or actual["evidence_kind"]!="inconsistency_dual" or actual["full_solution_family_established"] is not False or canonical(actual)!=saved):
        raise ValueError("saved inconsistency proof differs from actual independent dual verification")
    return "INCONSISTENT",expected,None,{"basis_assertion_sha256":None,"basis_evidence_sha256":None,"native_verification_report_sha256":digest(saved),"inconsistency_evidence_sha256":digest(er)}


def verify(raw,bundle_raw,schema,evidence_schema,basis_schema,basis_evidence_schema,rank_schema,rank_evidence_schema):
    """Pure independent source-bound proof replay. No synthesis calls."""
    if any(not 0<len(blob)<=linear_system.MAX_INPUT for blob in (evidence_schema,basis_schema,basis_evidence_schema,rank_schema,rank_evidence_schema)):
        raise ValueError("affine bundle schema byte limit")
    source,_,_,m,n=linear_system.prepare_assertion(raw,schema)
    d,pins=validate_bundle(raw,bundle_raw,source,schema,evidence_schema,basis_schema,basis_evidence_schema,rank_schema,rank_evidence_schema,m,n)
    basis=d["status"]=="BASIS_VERIFIED"
    if basis:fact,status,k,artifact_pins=verify_basis(source,raw,d,basis_schema,basis_evidence_schema,rank_schema,rank_evidence_schema,m,n)
    else:fact,status,k,artifact_pins=verify_dual(source,raw,d,schema,evidence_schema,rank_schema,rank_evidence_schema)
    if d["source_claim_status"]!=status or d["established_system_fact"]!=fact or d["source_claim_established"] is not (status=="ACCEPTED"):
        raise ValueError("bundle original source claim disposition differs from independent proof")
    report={"format":FORMAT,"status":"VERIFIED_DECISIVE_BUNDLE","bundle_kind":d["status"],"bundle_sha256":digest(bundle_raw),**pins,
            "source_claim_id":source["claim_id"],"source_claim":source["claim"],"source_claim_status":status,"source_claim_established":status=="ACCEPTED",
            "field":"Q","shape":[m,n],"established_system_fact":fact,"basis_columns":k,"full_solution_family_established":basis,
            "basis_applicable":basis,"original_source_binding_verified":True,"native_report_byte_match":True,
            **artifact_pins,"producer_execution_replayed":False,"producer_authenticated":False,"scientific_truth_established":False,
            "canonical_promotion_authorized":False,"numerical_conditioning_assessed":False,"solver_completeness_claimed":False}
    if len(canonical(report))>MAX_REPORT:raise ValueError("affine bundle verification report byte limit")
    return report


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("source",type=Path);parser.add_argument("bundle",type=Path)
    parser.add_argument("--input-sha256",required=True);parser.add_argument("--bundle-sha256",required=True)
    parser.add_argument("--schema-sha256",required=True);parser.add_argument("--system-evidence-schema-sha256",required=True)
    parser.add_argument("--basis-schema-sha256",required=True);parser.add_argument("--basis-evidence-schema-sha256",required=True)
    parser.add_argument("--rank-schema-sha256",required=True);parser.add_argument("--rank-evidence-schema-sha256",required=True)
    parser.add_argument("--expect-family-status",required=True,choices=("BASIS_VERIFIED","INCONSISTENT_VERIFIED"));parser.add_argument("--expect-source-status",required=True,choices=("ACCEPTED","REJECTED"))
    parser.add_argument("--compare-report",type=Path);parser.add_argument("--report-sha256")
    args=parser.parse_args(argv)
    try:
        if (args.compare_report is None)!=(args.report_sha256 is None):raise ValueError("saved report requires independent raw digest")
        raw=pinned_bytes(args.source,args.input_sha256,linear_system.MAX_INPUT);bundle=pinned_bytes(args.bundle,args.bundle_sha256,MAX_BUNDLE)
        schemas=[pinned_bytes(path,pin,linear_system.MAX_INPUT) for path,pin in ((linear_system.ASSERTION_SCHEMA,args.schema_sha256),
            (linear_system.EVIDENCE_SCHEMA,args.system_evidence_schema_sha256),(affine_basis.ASSERTION_SCHEMA,args.basis_schema_sha256),
            (affine_basis.EVIDENCE_SCHEMA,args.basis_evidence_schema_sha256),(matrix_rank.ASSERTION_SCHEMA,args.rank_schema_sha256),
            (matrix_rank.EVIDENCE_SCHEMA,args.rank_evidence_schema_sha256))]
        report=verify(raw,bundle,*schemas)
        if report["bundle_kind"]!=args.expect_family_status or report["source_claim_status"]!=args.expect_source_status:
            raise ValueError("affine bundle family/source disposition differs from independent expectation")
        output=canonical(report)
        if args.compare_report is not None and pinned_bytes(args.compare_report,args.report_sha256,MAX_REPORT)!=output:
            raise ValueError("saved bundle verification report differs from independently recomputed bytes")
    except ValidationError:parser.error("affine bundle source or evidence schema validation failed")
    except (OSError,ValueError,TypeError,KeyError,RecursionError) as exc:parser.error(f"affine bundle verification failed: {exc}")
    sys.stdout.buffer.write(output);return 0


if __name__=="__main__":raise SystemExit(main())
