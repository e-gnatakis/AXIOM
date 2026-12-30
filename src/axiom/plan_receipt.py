"""Recompute a pinned dependency plan and its exact portable workflow receipt."""
import argparse
import json
from pathlib import Path
import re
import sys

from jsonschema import Draft202012Validator, ValidationError

from axiom.exact import digest, encoded
from axiom.exact_cli import MAX_FILE_BYTES, load_json
from axiom.safe_read import open_regular
from axiom.validate import BundleValidationError
from axiom.verification_plan import (
    PLAN_SCHEMA_06, PLAN_FORMAT_06, PLAN_SCHEMA_07, PLAN_FORMAT_07,
    load_plan, run_plan, serialized,
)

FORMAT = "AXIOM-PLAN-RECEIPT/0.1"
VERIFY_FORMAT = "AXIOM-PLAN-RECEIPT-VERIFICATION/0.1"
RECEIPT_SCHEMA = PLAN_SCHEMA_06.with_name("plan-receipt-0.1.schema.json")
FORMAT_02 = "AXIOM-PLAN-RECEIPT/0.2"
VERIFY_FORMAT_02 = "AXIOM-PLAN-RECEIPT-VERIFICATION/0.2"
RECEIPT_SCHEMA_02 = PLAN_SCHEMA_07.with_name("plan-receipt-0.2.schema.json")
MAX_RECEIPT_BYTES = 64 * 1024


def pinned_bytes(path, expected, limit):
    if re.fullmatch(r"[a-f0-9]{64}", expected) is None:
        raise ValueError("expected independent lowercase SHA-256 pin")
    with open_regular(path) as file:
        raw = file.read(limit + 1)
    if not raw or len(raw) > limit:
        raise ValueError("empty artifact or exceeded byte limit")
    if digest(raw) != expected:
        raise ValueError("artifact SHA-256 differs from independent pin")
    return raw


def plan_artifacts(step):
    """Only declarations already validated in the pinned plan, no receipt paths."""
    if step["method"] == "validate-bundle":
        return [{"role": "bundle_manifest", "path": step["bundle"] + "/bundle.json",
                 "sha256": step["manifest_sha256"]}]
    if step["method"] == "replay-exact":
        return [{"role": role, **spec} for role, spec in sorted(step["artifacts"].items())]
    role = "smt2" if step["method"] == "check-smt2" else "assertion"
    refs = [{"role": role, **step["artifact"]}]
    for role in ("record", "report"):
        if role in step:
            refs.append({"role": role, **step[role]})
    return refs


def receipt_bytes(args):
    """Recompute all executed steps; never validate received report/receipt by shape alone."""
    plan_schema = pinned_bytes(PLAN_SCHEMA_06, args.plan_schema_sha256, MAX_RECEIPT_BYTES)
    receipt_schema = pinned_bytes(RECEIPT_SCHEMA, args.receipt_schema_sha256, MAX_RECEIPT_BYTES)
    saved_report = pinned_bytes(args.report, args.report_sha256, MAX_FILE_BYTES)
    plan = load_plan(args.plan, args.plan_sha256)
    if plan["format"] != PLAN_FORMAT_06:
        raise ValueError("receipt 0.1 supports dependency plan 0.6 only")
    actual = run_plan(args.plan, args.root, args.plan_sha256)
    # Match the exact raw CLI representation, not an attacker-chosen equivalent JSON.
    actual_bytes = (serialized(actual) + "\n").encode("utf-8")
    if actual_bytes != saved_report:
        raise ValueError("saved report bytes differ from actual local replay")
    # Also refuse schema replacement during replay.
    if pinned_bytes(PLAN_SCHEMA_06, args.plan_schema_sha256, MAX_RECEIPT_BYTES) != plan_schema:
        raise ValueError("plan schema changed during replay")
    if pinned_bytes(RECEIPT_SCHEMA, args.receipt_schema_sha256, MAX_RECEIPT_BYTES) != receipt_schema:
        raise ValueError("receipt schema changed during replay")
    steps = {step["id"]: step for step in plan["steps"]}
    entries = []
    for entry in actual["steps"]:
        step = steps[entry["id"]]
        envelope = entry["envelope"]
        entries.append({
            "id": entry["id"], "method": step["method"], "state": entry["state"],
            "decision_status": entry["decision_status"],
            "expected_status": step.get("expected_status", "VALIDATED"),
            "requires": entry["requires"], "blocked_by": entry["blocked_by"],
            "declared_artifacts": plan_artifacts(step),
            "schema_pins": {name: value for name, value in step.items() if name.endswith("schema_sha256")},
            "envelope_sha256": digest(encoded(envelope)) if envelope is not None else None,
        })
    receipt = {
        "format": FORMAT, "plan_format": PLAN_FORMAT_06, "plan_id": actual["plan_id"],
        "plan_sha256": args.plan_sha256, "plan_schema_sha256": args.plan_schema_sha256,
        "report_format": actual["format"], "report_sha256": args.report_sha256,
        "receipt_schema_sha256": args.receipt_schema_sha256,
        "plan_status": actual["status"], "plan_exit_code": 1 if actual["counts"]["not_run"] else 0,
        "counts": actual["counts"], "steps": entries,
        "executed_steps_recomputed": True, "scientific_truth_established": False,
        "producer_authenticated": False, "canonical_promotion_authorized": False,
    }
    Draft202012Validator(json.loads(receipt_schema)).validate(receipt)
    raw = encoded(receipt) + b"\n"
    if len(raw) > MAX_RECEIPT_BYTES:
        raise ValueError("receipt exceeds byte limit")
    return raw


def verify(args):
    received = pinned_bytes(args.receipt, args.receipt_sha256, MAX_RECEIPT_BYTES)
    actual = receipt_bytes(args)
    # Never parse the received receipt or follow any path inside it.
    if received != actual:
        raise ValueError("received receipt differs from actual local replay")
    receipt = json.loads(actual)
    return encoded({
        "format": VERIFY_FORMAT, "status": "CONSISTENT",
        "receipt_sha256": args.receipt_sha256, "plan_sha256": args.plan_sha256,
        "report_sha256": args.report_sha256, "plan_status": receipt["plan_status"],
        "plan_exit_code": receipt["plan_exit_code"], "counts": receipt["counts"],
        "executed_steps_recomputed": True, "received_receipt_paths_accessed": False,
        "scientific_truth_established": False, "producer_authenticated": False,
        "canonical_promotion_authorized": False,
    }) + b"\n"



def formal_plan_artifacts(step):
    """Retain the explicit certificate/evidence roles of reviewed plan 0.7."""
    refs = plan_artifacts(step)
    for role in ("certificate", "evidence"):
        if step.get(role) is not None:
            refs.append({"role": role, **step[role]})
    return refs


def receipt_bytes_v02(args):
    """Explicit plan 0.7 receipt; exact replay and all preflight pins, including NOT_RUN."""
    plan_schema = pinned_bytes(PLAN_SCHEMA_07, args.plan_schema_sha256, MAX_RECEIPT_BYTES)
    receipt_schema = pinned_bytes(RECEIPT_SCHEMA_02, args.receipt_schema_sha256, MAX_RECEIPT_BYTES)
    saved_report = pinned_bytes(args.report, args.report_sha256, MAX_FILE_BYTES)
    plan = load_plan(args.plan, args.plan_sha256, args.plan_schema_sha256)
    if plan["format"] != PLAN_FORMAT_07:
        raise ValueError("receipt 0.2 supports dependency plan 0.7 only")
    actual = run_plan(args.plan, args.root, args.plan_sha256,
                      plan_schema_sha256=args.plan_schema_sha256)
    if (serialized(actual) + "\n").encode("utf-8") != saved_report:
        raise ValueError("saved report bytes differ from actual local replay")
    if pinned_bytes(args.report, args.report_sha256, MAX_FILE_BYTES) != saved_report:
        raise ValueError("saved report changed during receipt replay")
    if pinned_bytes(PLAN_SCHEMA_07, args.plan_schema_sha256, MAX_RECEIPT_BYTES) != plan_schema:
        raise ValueError("plan schema changed during replay")
    if pinned_bytes(RECEIPT_SCHEMA_02, args.receipt_schema_sha256, MAX_RECEIPT_BYTES) != receipt_schema:
        raise ValueError("receipt schema changed during replay")
    steps = {step["id"]: step for step in plan["steps"]}
    entries = []
    for entry in actual["steps"]:
        step = steps[entry["id"]]
        envelope = entry["envelope"]
        refs = formal_plan_artifacts(step)
        schemas = {name: value for name, value in step.items() if name.endswith("schema_sha256")}
        declared_pins = {ref["role"]: ref["sha256"] for ref in refs}
        declared_pins.update({name.removesuffix("_sha256"): value for name, value in schemas.items()})
        # The 0.7 runner preflights every step before starting any backend,
        # including a future NOT_RUN step. Bind that actual preflight map.
        if (entry["method"] != step["method"] or entry["preflight_status"] != "PIN_CHECKED"
                or entry["preflight_pins"] != declared_pins):
            raise ValueError("actual preflight differs from reviewed artifact/schema roles")
        entries.append({
            "id": entry["id"], "method": step["method"], "state": entry["state"],
            "claim_id": step.get("claim_id"), "declared_source_commit": step.get("source_commit"),
            "decision_status": entry["decision_status"],
            "expected_status": step.get("expected_status", "VALIDATED"),
            "requires": entry["requires"], "blocked_by": entry["blocked_by"],
            "declared_artifacts": refs, "schema_pins": schemas,
            "preflight_status": entry["preflight_status"], "preflight_pins": entry["preflight_pins"],
            "envelope_status": envelope["status"] if envelope is not None else None,
            "envelope_sha256": digest(encoded(envelope)) if envelope is not None else None,
        })
    receipt = {
        "format": FORMAT_02, "plan_format": PLAN_FORMAT_07, "plan_id": actual["plan_id"],
        "plan_sha256": args.plan_sha256, "plan_schema_sha256": args.plan_schema_sha256,
        "report_format": actual["format"], "report_sha256": args.report_sha256,
        "receipt_schema_sha256": args.receipt_schema_sha256,
        "plan_status": actual["status"], "plan_exit_code": 1 if actual["counts"]["not_run"] else 0,
        "counts": actual["counts"], "steps": entries,
        "executed_steps_recomputed": True, "scientific_truth_established": False,
        "producer_authenticated": False, "canonical_promotion_authorized": False,
    }
    Draft202012Validator(load_json(receipt_schema)).validate(receipt)
    raw = encoded(receipt) + b"\n"
    if len(raw) > MAX_RECEIPT_BYTES:
        raise ValueError("receipt exceeds byte limit")
    return raw


def verify_v02(args):
    """Compare exact bytes to fresh replay; never parse or follow a received receipt."""
    received = pinned_bytes(args.receipt, args.receipt_sha256, MAX_RECEIPT_BYTES)
    actual = receipt_bytes_v02(args)
    if received != actual:
        raise ValueError("received receipt differs from actual local replay")
    receipt = load_json(actual)
    return encoded({
        "format": VERIFY_FORMAT_02, "status": "CONSISTENT",
        "receipt_sha256": args.receipt_sha256, "receipt_schema_sha256": args.receipt_schema_sha256,
        "plan_sha256": args.plan_sha256, "plan_schema_sha256": args.plan_schema_sha256,
        "report_sha256": args.report_sha256, "plan_status": receipt["plan_status"],
        "plan_exit_code": receipt["plan_exit_code"], "counts": receipt["counts"],
        "executed_steps_recomputed": True, "received_receipt_paths_accessed": False,
        "scientific_truth_established": False, "producer_authenticated": False,
        "canonical_promotion_authorized": False,
    }) + b"\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("create", "verify"):
        cli = commands.add_parser(name)
        cli.add_argument("--receipt-version", choices=("0.1", "0.2"), default="0.1",
                         help="explicit receipt version: 0.1 for plan 0.6, 0.2 for plan 0.7")
        cli.add_argument("--plan", type=Path, required=True)
        cli.add_argument("--root", type=Path, required=True)
        cli.add_argument("--plan-sha256", required=True)
        cli.add_argument("--plan-schema-sha256", required=True)
        cli.add_argument("--report", type=Path, required=True)
        cli.add_argument("--report-sha256", required=True)
        cli.add_argument("--receipt-schema-sha256", required=True)
        if name == "verify":
            cli.add_argument("--receipt", type=Path, required=True)
            cli.add_argument("--receipt-sha256", required=True)
    args = parser.parse_args(argv)
    try:
        if args.receipt_version == "0.2":
            raw = receipt_bytes_v02(args) if args.command == "create" else verify_v02(args)
        else:
            raw = receipt_bytes(args) if args.command == "create" else verify(args)
    except ValidationError:
        parser.error("plan or generated receipt schema validation failed")
    except (OSError, ValueError, TypeError, KeyError, BundleValidationError, RecursionError) as exc:
        parser.error(f"receipt verification failed: {exc}")
    sys.stdout.buffer.write(raw)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
