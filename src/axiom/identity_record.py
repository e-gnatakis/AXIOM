"""Portable common verification records for independently checked identity certificates."""
import argparse
from dataclasses import dataclass
from typing import Callable
from datetime import datetime, timezone
from pathlib import Path
import re
import sys

from jsonschema import Draft202012Validator, ValidationError

from axiom import __version__
from axiom.exact import SCHEMA, digest, encoded
from axiom.exact_cli import load_json
from axiom.identity_certificate import CERT_SCHEMA, MAX_CERTIFICATE, certificate_verification_report
from axiom.plan_receipt import pinned_bytes
from axiom.polynomial_identity import IDENTITY_SCHEMA, MAX_INPUT
from axiom.timestamps import timestamp_order_key

MAX_RECORD=64*1024
MAX_REPORT=64*1024
BACKEND="AXIOM independent integer polynomial identity certificate verifier"


@dataclass(frozen=True)
class FormalProfile:
    assertion_schema: Path
    certificate_schema: Path
    report: Callable
    backend: str
    record_prefix: str
    proof_flag: str
    assumptions: tuple
    limitations: tuple
    description: str


IDENTITY_PROFILE=FormalProfile(
    IDENTITY_SCHEMA,CERT_SCHEMA,certificate_verification_report,BACKEND,"cvr:identity:",
    "polynomial_identity_established",
    ("The reviewed input is a formal equality in the declared rational polynomial ring, not an informal scientific claim.",
     "The independent integer normalization, exact arithmetic implementation and the pinned schemas are trusted.",
     "Declared source commit, producer identity and historical execution time are not authenticated."),
    ("ACCEPTED establishes only the submitted polynomial identity; REJECTED provides an exact independently evaluated counterexample and does not prove that identity.",
     "Only bounded polynomial expressions supported by the exact certificate verifier are covered; inconclusive non-proof records cannot be exported.",
     "No general theorem, scientific truth or canonical registry admission is established."),
    __doc__,
)

def build_record(args,result,report,started_at,completed_at,cvr_schema,profile=IDENTITY_PROFILE):
    if timestamp_order_key(started_at)>timestamp_order_key(completed_at):
        raise ValueError("recorded completion precedes start")
    if not re.fullmatch(r"[a-f0-9]{40}",args.source_commit):
        raise ValueError("expected full declared AXIOM source commit SHA")
    if result["verified_outcome"] not in ("ACCEPTED","REJECTED") or result["verified_outcome"]!=args.expect_status:
        raise ValueError("independently verified formal outcome differs from expected status")
    record={
        "format":"AXIOM-VERIFICATION-RECORD/0.1",
        "created_at":completed_at,
        "claim":{"reference":{"kind":"axiom_claim","value":args.claim_id},
                 "statement_digest":args.input_sha256,"statement_media_type":"application/json"},
        "verification":{
            "method":"formal_proof",
            "backend":{"name":profile.backend,"version":"0.1"},
            "status":result["verified_outcome"],"started_at":started_at,"completed_at":completed_at,
            "subject":[{"role":"assertion","path":"assertion.json","sha256":args.input_sha256},
                       {"role":"certificate","path":"certificate.json","sha256":args.certificate_sha256}],
            "configuration":[{"path":profile.assertion_schema.name,"sha256":args.schema_sha256},
                             {"path":profile.certificate_schema.name,"sha256":args.certificate_schema_sha256},
                             {"path":"verification-record-0.1.schema.json","sha256":args.cvr_schema_sha256}],
            "report":{"media_type":"application/json","sha256":digest(report)},
        },
        "provenance":{"producer":"AXIOM","producer_version":__version__,
                      "source_repository":"https://github.com/e-gnatakis/AXIOM","source_commit":args.source_commit},
        "trust_assumptions":list(profile.assumptions),
        "limitations":list(profile.limitations),
    }
    record["record_id"]=profile.record_prefix+digest(encoded(record))
    Draft202012Validator(load_json(cvr_schema)).validate(record)
    return record


def execute(args,profile=IDENTITY_PROFILE):
    """Recheck the pinned certificate by the independent integer verifier."""
    raw=pinned_bytes(args.assertion,args.input_sha256,MAX_INPUT)
    schema=pinned_bytes(profile.assertion_schema,args.schema_sha256,MAX_INPUT)
    certificate=pinned_bytes(args.certificate,args.certificate_sha256,MAX_CERTIFICATE)
    cert_schema=pinned_bytes(profile.certificate_schema,args.certificate_schema_sha256,MAX_INPUT)
    cvr_schema=pinned_bytes(SCHEMA,args.cvr_schema_sha256,MAX_RECORD)
    if load_json(raw)["claim_id"]!=args.claim_id:
        raise ValueError("assertion claim differs from independent expected claim")
    started=datetime.now(timezone.utc).isoformat()
    result=profile.report(raw,schema,certificate,cert_schema,args.input_sha256,args.schema_sha256,
                                           args.certificate_schema_sha256,args.certificate_sha256)
    completed=datetime.now(timezone.utc).isoformat()
    report=encoded(result)+b"\n"
    record=build_record(args,result,report,started,completed,cvr_schema,profile)
    return record,report,raw,certificate,cvr_schema


def recheck(args,profile=IDENTITY_PROFILE):
    record_raw=pinned_bytes(args.record,args.record_sha256,MAX_RECORD)
    report_raw=pinned_bytes(args.report,args.report_sha256,MAX_REPORT)
    record=load_json(record_raw)
    _,actual_report,_,_,cvr_schema=execute(args,profile)
    Draft202012Validator(load_json(cvr_schema)).validate(record)
    if actual_report!=report_raw:
        raise ValueError("report differs from fresh independent certificate verification")
    expected=build_record(args,load_json(actual_report),actual_report,
                          record["verification"]["started_at"],record["verification"]["completed_at"],cvr_schema,profile)
    if encoded(expected)+b"\n"!=record_raw:
        raise ValueError("record differs from independently reconstructed formal CVR")
    return {"consistent":True,"recorded_status":expected["verification"]["status"],
            "record_id":expected["record_id"],"claim_id":args.claim_id,
            "record_sha256":args.record_sha256,"report_sha256":args.report_sha256,
            "assertion_sha256":args.input_sha256,"schema_sha256":args.schema_sha256,
            "certificate_sha256":args.certificate_sha256,"certificate_schema_sha256":args.certificate_schema_sha256,
            "cvr_schema_sha256":args.cvr_schema_sha256,"independent_certificate_recomputed":True,
            profile.proof_flag:expected["verification"]["status"]=="ACCEPTED",
            "producer_authenticated":False,"scientific_truth_established":False,
            "canonical_promotion_authorized":False}


def main(argv=None,profile=IDENTITY_PROFILE):
    parser=argparse.ArgumentParser(description=profile.description)
    methods=parser.add_subparsers(dest="command",required=True)
    for name in ("export","recheck"):
        sub=methods.add_parser(name)
        sub.add_argument("assertion",type=Path)
        sub.add_argument("--input-sha256",required=True)
        sub.add_argument("--schema-sha256",required=True)
        sub.add_argument("--certificate",type=Path,required=True)
        sub.add_argument("--certificate-sha256",required=True)
        sub.add_argument("--certificate-schema-sha256",required=True)
        sub.add_argument("--cvr-schema-sha256",required=True)
        sub.add_argument("--claim-id",required=True)
        sub.add_argument("--source-commit",required=True,help="declared producer revision, not authenticated")
        sub.add_argument("--expect-status",required=True,choices=("ACCEPTED","REJECTED"))
    methods.choices["export"].add_argument("--output-dir",type=Path,required=True)
    for name in ("record","report"):
        methods.choices["recheck"].add_argument("--"+name,type=Path,required=True)
        methods.choices["recheck"].add_argument("--"+name+"-sha256",required=True)
    args=parser.parse_args(argv)
    try:
        if args.command=="export":
            record,report,raw,cert,_=execute(args,profile)
            record_raw=encoded(record)+b"\n"
            if len(record_raw)>MAX_RECORD or len(report)>MAX_REPORT:
                raise ValueError("formal record/report exceeds local size limit")
            args.output_dir.mkdir(exist_ok=False)
            for name,data in (("assertion.json",raw),("certificate.json",cert),("report.json",report),("record.json",record_raw)):
                (args.output_dir/name).write_bytes(data)
            result={"record_id":record["record_id"],"recorded_status":record["verification"]["status"],
                    "record_sha256":digest(record_raw),"report_sha256":digest(report),
                    "certificate_sha256":args.certificate_sha256,"assertion_sha256":args.input_sha256,
                    "canonical_promotion_authorized":False}
        else:
            result=recheck(args,profile)
    except ValidationError:
        parser.error("formal record or certificate schema validation failed")
    except (OSError,ValueError,TypeError,KeyError,RecursionError) as exc:
        name="formal identity record" if profile is IDENTITY_PROFILE else "formal interval record"
        parser.error(f"{name} failed: {exc}")
    sys.stdout.buffer.write(encoded(result)+b"\n")
    return 0


if __name__=="__main__":
    raise SystemExit(main())
