"""Recompute typed raw-source mappings before any dependency-plan backend runs."""
import argparse
import csv
from pathlib import Path
import sys

from jsonschema import Draft202012Validator, ValidationError

from axiom import annual_claim, palmer_claim
from axiom.exact import digest, encoded
from axiom.exact_cli import load_json, MAX_FILE_BYTES
from axiom.plan_receipt import pinned_bytes, MAX_RECEIPT_BYTES
from axiom.validate import BundleValidationError
from axiom.verification_plan import (
    PLAN_SCHEMA_06, PLAN_FORMAT_06, load_plan, dependency_order, rooted_path, run_plan, serialized,
)

FORMAT = "AXIOM-SOURCE-BOUND-PLAN/0.1"
RESULT_FORMAT = "AXIOM-SOURCE-BOUND-PLAN-RESULT/0.1"
BINDING_SCHEMA = PLAN_SCHEMA_06.with_name("source-bound-plan-0.1.schema.json")
PROFILES = {
    "annual-co2": (annual_claim, annual_claim.FINITE_SCHEMA, "replay-finite-record"),
    "palmer-mass": (palmer_claim, palmer_claim.RATIONAL_SCHEMA, "replay-rational-record"),
}


def local_root(root):
    if root.is_symlink() or not root.is_dir():
        raise ValueError("expected trusted local root directory")
    return root.resolve(strict=True)


def check_mappings(args):
    """Derive mapped assertion bytes; no method/backend check is executed here."""
    root, claims = local_root(args.root), local_root(args.claim_root)
    schema = pinned_bytes(BINDING_SCHEMA,args.binding_schema_sha256,MAX_RECEIPT_BYTES)
    pinned_bytes(PLAN_SCHEMA_06,args.plan_schema_sha256,MAX_RECEIPT_BYTES)
    raw = pinned_bytes(args.bindings,args.bindings_sha256,MAX_RECEIPT_BYTES)
    bindings = load_json(raw)
    Draft202012Validator(load_json(schema)).validate(bindings)
    if bindings["plan_sha256"] != args.plan_sha256:
        raise ValueError("binding manifest differs from independent plan pin")
    plan = load_plan(args.plan,args.plan_sha256)
    if plan["format"] != PLAN_FORMAT_06:
        raise ValueError("source-bound plan supports dependency plan 0.6 only")
    order = dependency_order(plan["steps"])
    mapped = {}
    for entry in bindings["bindings"]:
        if entry["step_id"] in mapped:
            raise ValueError("duplicate source binding step")
        mapped[entry["step_id"]] = entry
    if set(mapped) != {step["id"] for step in order}:
        raise ValueError("expected exactly one source binding for each plan step")
    # Validate all identities before any file derivation; no permissive
    # fallback for unsupported methods or bindings.
    for step in order:
        binding = mapped[step["id"]]
        module, assertion_schema, method = PROFILES[binding["profile"]]
        if (step["method"] != method or step["claim_kind"] != "axiom_claim"
                or binding["assertion_schema_sha256"] != step["schema_sha256"]
                or binding["assertion_sha256"] != step["artifact"]["sha256"]):
            raise ValueError("source binding and plan method/assertion/schema differ")
    results = []
    for step in order:
        binding = mapped[step["id"]]
        module, assertion_schema, _ = PROFILES[binding["profile"]]
        mapping_schema = pinned_bytes(module.MAPPING_SCHEMA,binding["mapping_schema_sha256"],MAX_RECEIPT_BYTES)
        pinned_bytes(assertion_schema,binding["assertion_schema_sha256"],MAX_RECEIPT_BYTES)
        claim = load_json(pinned_bytes(rooted_path(claims,binding["claim"]["path"]),
                                     binding["claim"]["sha256"],module.MAX_CLAIM))
        Draft202012Validator(load_json(mapping_schema)).validate(claim)
        if claim["claim_id"] != step["claim_id"] or claim["source_sha256"] != binding["source"]["sha256"]:
            raise ValueError("source binding claim identity or source digest differs")
        source = pinned_bytes(rooted_path(root,binding["source"]["path"]),
                              binding["source"]["sha256"],module.MAX_SOURCE)
        archived = pinned_bytes(rooted_path(root,step["artifact"]["path"]),
                                binding["assertion_sha256"],module.MAX_CLAIM)
        generated, derived = module.compile_claim(claim,source)
        if generated != archived:
            raise ValueError(f"step {step['id']} compiled source assertion differs from pinned archive")
        results.append({"id":step["id"],"profile":binding["profile"],
                        "claim_id":claim["claim_id"],"claim":binding["claim"],"source":binding["source"],
                        "mapping_schema_sha256":binding["mapping_schema_sha256"],
                        "assertion":step["artifact"],"assertion_schema_sha256":binding["assertion_schema_sha256"],
                        "mapping_status":"MATCHES_PINNED_ASSERTION","derived":derived})
    return results


def execute(args):
    if (args.compare_report is None) != (args.report_sha256 is None):
        raise ValueError("saved report and independent report SHA-256 must both be supplied")
    saved = None if args.compare_report is None else pinned_bytes(args.compare_report,args.report_sha256,MAX_FILE_BYTES)
    mappings = check_mappings(args)
    plan_report = run_plan(args.plan,args.root,args.plan_sha256)
    # Recheck source bindings after execution; report only unchanged trusted
    # local inputs. This is not a hostile mutable filesystem sandbox.
    if check_mappings(args) != mappings:
        raise ValueError("source binding inputs changed during plan execution")
    for mapping, step in zip(mappings,plan_report["steps"]):
        if mapping["id"] != step["id"]:
            raise ValueError("mapped step ordering differs from actual plan")
        mapping["backend_state"] = step["state"]
        mapping["backend_decision_status"] = step["decision_status"]
    report = {"format":RESULT_FORMAT,"bindings_sha256":args.bindings_sha256,
              "binding_schema_sha256":args.binding_schema_sha256,"plan_sha256":args.plan_sha256,
              "plan_schema_sha256":args.plan_schema_sha256,"plan_status":plan_report["status"],
              "counts":{"mapped":len(mappings),**plan_report["counts"]},"mappings":mappings,
              "plan_report":plan_report,"plan_report_sha256":digest((serialized(plan_report)+"\n").encode("utf-8")),
              "raw_measurement_replication":False,
              "scientific_truth_established":False,"producer_authenticated":False,
              "canonical_promotion_authorized":False}
    raw = encoded(report)+b"\n"
    if len(raw)>MAX_FILE_BYTES:
        raise ValueError("source-bound plan report exceeds byte limit")
    if saved is not None and saved != raw:
        raise ValueError("saved source-bound report differs from independently reproduced report")
    return raw, 1 if plan_report["counts"]["not_run"] else 0


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("plan","bindings"):
        parser.add_argument("--"+name,type=Path,required=True)
        parser.add_argument("--"+name+"-sha256",required=True)
    parser.add_argument("--plan-schema-sha256",required=True)
    parser.add_argument("--binding-schema-sha256",required=True)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--claim-root",type=Path,required=True)
    parser.add_argument("--compare-report",type=Path)
    parser.add_argument("--report-sha256")
    args=parser.parse_args(argv)
    try:
        raw, code=execute(args)
    except ValidationError:
        parser.error("source binding, plan or typed claim schema validation failed")
    except (OSError,ValueError,TypeError,KeyError,RecursionError,csv.Error,BundleValidationError) as exc:
        parser.error(f"source-bound plan failed: {exc}")
    sys.stdout.buffer.write(raw)
    return code


if __name__=="__main__":
    raise SystemExit(main())
