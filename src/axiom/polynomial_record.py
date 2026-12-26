"""Export and independently replay portable CVRs for finite polynomial assertions."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re

from jsonschema import Draft202012Validator, ValidationError

from axiom import __version__
from axiom.exact import SCHEMA, digest, encoded
from axiom.exact_cli import CLAIM_KINDS, _read_local, load_json
from axiom.finite_record import require_pin
from axiom.polynomial_check import POLYNOMIAL_SCHEMA, MAX_BITS, check_assertion
from axiom.rational_record import validate_rational_result
from axiom.validate import SCHEMA_PATH
from axiom.timestamps import timestamp_order_key


POLYNOMIAL_RESULT_SCHEMA = SCHEMA_PATH.with_name("finite-polynomial-result-0.1.schema.json")


def validate_polynomial_result(result, schema):
    """Reuse exact rational witness invariants with the stricter polynomial schema."""
    validate_rational_result(result, schema)
    witness = result["counterexample"]
    if witness is not None:
        values = [*witness["assignment"].values(), *witness["assumption_lhs"], witness["conclusion_lhs"]]
        for value in values:
            if abs(value["num"]).bit_length() > MAX_BITS or value["den"].bit_length() > MAX_BITS:
                raise ValueError("polynomial witness exceeds exact arithmetic bit limit")
    return result


def build_record(args, result, report, started_at, completed_at):
    if timestamp_order_key(started_at) > timestamp_order_key(completed_at):
        raise ValueError("recorded completion precedes start")
    provenance = {"producer": "AXIOM", "producer_version": __version__}
    if args.source_commit is not None:
        if not re.fullmatch(r"[a-f0-9]{40}", args.source_commit):
            raise ValueError("expected full AXIOM commit SHA")
        provenance.update(source_repository="https://github.com/e-gnatakis/AXIOM",
                          source_commit=args.source_commit)
    record = {
        "format": "AXIOM-VERIFICATION-RECORD/0.1",
        "created_at": completed_at,
        "claim": {"reference": {"kind": args.claim_kind, "value": args.claim_id},
                  "statement_digest": args.input_sha256,
                  "statement_media_type": "application/json"},
        "verification": {
            "method": "test",
            "backend": {"name": "AXIOM finite polynomial grid enumeration", "version": "0.1"},
            "status": result["status"],
            "started_at": started_at, "completed_at": completed_at,
            "subject": [{"role": "assertion", "path": "assertion.json", "sha256": args.input_sha256}],
            "configuration": [
                {"path": "finite-polynomial-assertion-0.1.schema.json", "sha256": args.schema_sha256},
                {"path": "finite-polynomial-result-0.1.schema.json", "sha256": args.result_schema_sha256}],
            "report": {"media_type": "application/json", "sha256": digest(report)},
        },
        "provenance": provenance,
        "trust_assumptions": [
            "The finite polynomial grid assertion and its connection to any informal or scientific claim require separate review.",
            "The local AXIOM implementation, Python Fraction / exact integer arithmetic and reviewed schema versions are trusted.",
            "Producer identity and historical execution time are not authenticated."],
        "limitations": [
            "Exhaustive enumeration is limited to the exact finite rational grid, polynomial assumptions and conclusion (not a continuous domain).",
            "Inputs are limited to 256 KiB, 8 variables, 16 assumptions, 16 monomials per constraint, degree 4, 2000 assignments and 4096-bit normalized exact arithmetic intermediates. An empty applicable domain is INCONCLUSIVE; REJECTED includes a concrete exact rational counterexample.",
            "This record does not establish a general theorem, scientific truth or canonical registry admission."],
    }
    record["record_id"] = "cvr:polynomial:" + digest(encoded(record))
    Draft202012Validator(load_json(SCHEMA.read_bytes())).validate(record)
    return record


def execute(args):
    """Actually run bounded polynomial enumeration and export the canonical report."""
    require_pin(POLYNOMIAL_SCHEMA.read_bytes(), args.schema_sha256, "polynomial assertion schema")
    schema_raw = POLYNOMIAL_RESULT_SCHEMA.read_bytes()
    require_pin(schema_raw, args.result_schema_sha256, "polynomial result schema")
    started = datetime.now(timezone.utc).isoformat()
    result = check_assertion(args.assertion, args.input_sha256, args.expect_status)
    completed = datetime.now(timezone.utc).isoformat()
    if (result["schema_sha256"] != args.schema_sha256 or result["claim_id"] != args.claim_id
            or result["assertion_sha256"] != args.input_sha256 or result["status"] != args.expect_status):
        raise ValueError("polynomial outcome, input, schema or claim identity differs from independent expectation")
    validate_polynomial_result(result, load_json(schema_raw))
    report = encoded(result)
    return build_record(args, result, report, started, completed), report


def recheck(args, record_raw, report_raw):
    require_pin(record_raw, args.record_sha256, "record")
    require_pin(report_raw, args.report_sha256, "report")
    record = load_json(record_raw)
    Draft202012Validator(load_json(SCHEMA.read_bytes())).validate(record)
    _, actual_report = execute(args)
    if actual_report != report_raw:
        raise ValueError("report differs from independently recomputed finite polynomial assertion")
    verification = record["verification"]
    start, end = verification["started_at"], verification["completed_at"]
    expected = build_record(args, load_json(actual_report), actual_report, start, end)
    if encoded(expected) != record_raw:
        raise ValueError("record differs from independently reconstructed polynomial CVR")
    return {
        "consistent": True,
        "recorded_status": expected["verification"]["status"],
        "record_id": expected["record_id"],
        "claim_id": args.claim_id,
        "assertion_recomputed": True,
        "assertion_sha256": args.input_sha256,
        "schema_sha256": args.schema_sha256,
        "result_schema_sha256": args.result_schema_sha256,
        "report_sha256": args.report_sha256,
        "record_sha256": args.record_sha256,
        "external_record_digest_checked": True,
        "external_report_digest_checked": True,
        "source_commit_field_checked": args.source_commit is not None,
        "proofs_executed": False,
        "producer_authenticated": False,
        "truth_established": False,
        "canonical_promotion_authorized": False,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    methods = parser.add_subparsers(dest="command", required=True)
    for name in ("run", "recheck"):
        sub = methods.add_parser(name)
        sub.add_argument("assertion", type=Path)
        sub.add_argument("--input-sha256", required=True)
        sub.add_argument("--schema-sha256", required=True)
        sub.add_argument("--result-schema-sha256", required=True)
        sub.add_argument("--claim-id", required=True)
        sub.add_argument("--claim-kind", choices=CLAIM_KINDS, default="axiom_claim")
        sub.add_argument("--expect-status", choices=("ACCEPTED", "REJECTED", "INCONCLUSIVE"), required=True)
        sub.add_argument("--source-commit", help="declared producer revision; independently reviewed on replay")
    methods.choices["run"].add_argument("--output-dir", type=Path, required=True)
    replay = methods.choices["recheck"]
    replay.add_argument("--record", type=Path, required=True)
    replay.add_argument("--record-sha256", required=True)
    replay.add_argument("--report", type=Path, required=True)
    replay.add_argument("--report-sha256", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "run":
            record, report = execute(args)
            record_raw = encoded(record)
            args.output_dir.mkdir(exist_ok=False)
            (args.output_dir / "record.json").write_bytes(record_raw)
            (args.output_dir / "report.json").write_bytes(report)
            result = {"record_id": record["record_id"], "recorded_status": record["verification"]["status"],
                      "record_sha256": digest(record_raw), "report_sha256": digest(report),
                      "canonical_promotion_authorized": False}
        else:
            result = recheck(args, _read_local(args.record), _read_local(args.report))
        output = json.dumps(result, indent=2, allow_nan=False)
    except ValidationError as exc:
        pointer = "/".join(map(str, exc.absolute_path))
        parser.error(f"record schema validation failed at {pointer or '<root>'}")
    except (OSError, ValueError, TypeError, KeyError, RecursionError) as exc:
        parser.error(f"polynomial record failed: {exc}")
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
