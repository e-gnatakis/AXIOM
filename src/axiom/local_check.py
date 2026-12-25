"""Explicit, read-only routing for two local AXIOM checks."""
import argparse
import json
from pathlib import Path

from jsonschema import Draft202012Validator, ValidationError

from axiom import __version__
from axiom.exact import digest
from axiom.exact_cli import CLAIM_KINDS, MAX_FILE_BYTES, _read_local, recheck
from axiom.validate import BundleValidationError, SCHEMA_PATH, validate_bundle

FORMAT = "AXIOM-LOCAL-CHECK/0.1"
RESULT_SCHEMA = SCHEMA_PATH.with_name("local-check-0.1.schema.json")


def envelope(method, status, provenance, result):
    return {
        "format": FORMAT,
        "method": method,
        "status": status,
        "producer": {"name": "AXIOM", "version": __version__},
        "provenance": provenance,
        "result": result,
        "claim_outcome": None,
        "proofs_executed": False,
        "truth_established": False,
        "producer_authenticated": False,
        "canonical_promotion_authorized": False,
    }


def validate_result_envelope(report):
    """Check strict shape and internal digest consistency, not authenticity.

    Standard JSON Schema cannot express equality between independent instance
    locations. Consumers should call this helper as well as replaying their
    independently pinned artifacts. It never authenticates the producer.
    """
    schema = json.loads(RESULT_SCHEMA.read_bytes())
    Draft202012Validator(schema).validate(report)
    hashes = {item["role"]: item["sha256"]
              for item in report["provenance"]["inputs"]}
    result = report["result"]
    if report["method"] == "validate-bundle":
        if hashes["bundle_manifest"] != result["manifest_sha256"]:
            raise ValueError("manifest digest differs between result and provenance")
        if result["evidence_files"] != len(result["verified_evidence_ids"]):
            raise ValueError("verified evidence count differs from result IDs")
    elif hashes["expected_keys"] != result["expected_keys_sha256"]:
        raise ValueError("expected key manifest digest differs between result and provenance")
    return report


def check_bundle(bundle):
    """Validate bundle structure and evidence; preserve exact manifest digest."""
    bundle = Path(bundle)
    manifest = bundle / "bundle.json"
    if bundle.is_symlink() or manifest.is_symlink() or not manifest.is_file():
        raise ValueError("expected local bundle directory with a regular manifest")
    result = validate_bundle(bundle, include_manifest_digest=True,
                             max_manifest_bytes=MAX_FILE_BYTES)
    return envelope("validate-bundle", "VALIDATED", {
        "backend": "AXIOM claim bundle validator",
        "inputs": [
            {"role": "bundle_manifest", "sha256": result["manifest_sha256"]},
            {"role": "schema", "sha256": digest(SCHEMA_PATH.read_bytes())},
        ],
    }, result)


def check_exact(args):
    """Reconstruct a bound exact-pairs record using the existing rechecker."""
    paths = {name: getattr(args, name) for name in
             ("reference", "candidate", "statement", "expected_keys", "record", "report")}
    files = {role: _read_local(path) for role, path in paths.items()}
    result = recheck(files["record"], files["report"], files["reference"], files["candidate"],
                     expected_count=args.expected_count, statement=files["statement"],
                     claim_id=args.claim_id, claim_kind=args.claim_kind,
                     source_commit=args.source_commit, report_sha256=args.report_sha256,
                     expect_status=args.expect_status, expected_keys_bytes=files["expected_keys"])
    return envelope("replay-exact", "CONSISTENT", {
        "backend": "AXIOM exact-pairs recheck",
        "inputs": [{"role": role, "sha256": digest(raw)} for role, raw in files.items()],
    }, result)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    methods = parser.add_subparsers(dest="method", required=True)
    bundle = methods.add_parser("validate-bundle", help="validate local claim bundle integrity")
    bundle.add_argument("bundle", type=Path)
    exact = methods.add_parser("replay-exact", help="recheck a bound keyed-byte comparison")
    exact.add_argument("reference", type=Path)
    exact.add_argument("candidate", type=Path)
    for name in ("statement", "expected-keys", "record", "report"):
        exact.add_argument("--" + name, required=True, type=Path)
    exact.add_argument("--expected-count", required=True, type=int)
    exact.add_argument("--claim-id", required=True)
    exact.add_argument("--claim-kind", choices=CLAIM_KINDS, default="axiom_claim")
    exact.add_argument("--source-commit")
    exact.add_argument("--report-sha256")
    exact.add_argument("--expect-status", choices=("ACCEPTED", "REJECTED"))
    args = parser.parse_args(argv)
    try:
        # Argparse rejects unknown methods before any artifact or backend runs.
        result = check_bundle(args.bundle) if args.method == "validate-bundle" else check_exact(args)
        validate_result_envelope(result)
        serialized = json.dumps(result, indent=2, allow_nan=False)
    except (OSError, ValueError, TypeError, ValidationError, BundleValidationError, RecursionError) as exc:
        parser.error(f"local check failed: {exc}")
    print(serialized)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
