"""Explicit, read-only routing for two local AXIOM checks."""
import argparse
import json
import re
from pathlib import Path

from jsonschema import Draft202012Validator, ValidationError

from axiom import __version__
from axiom.exact import digest, encoded
from axiom.exact_cli import CLAIM_KINDS, MAX_FILE_BYTES, _read_local, load_json, recheck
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


def check_bundle(bundle, pins=None):
    """Validate bundle structure and evidence; preserve exact manifest digest."""
    bundle = Path(bundle)
    manifest = bundle / "bundle.json"
    if bundle.is_symlink() or manifest.is_symlink() or not manifest.is_file():
        raise ValueError("expected local bundle directory with a regular manifest")
    result = validate_bundle(bundle, include_manifest_digest=True,
                             max_manifest_bytes=MAX_FILE_BYTES,
                             expected_manifest_sha256=pins["bundle_manifest"] if pins else None)
    return envelope("validate-bundle", "VALIDATED", {
        "backend": "AXIOM claim bundle validator",
        "inputs": [
            {"role": "bundle_manifest", "sha256": result["manifest_sha256"]},
            {"role": "schema", "sha256": digest(SCHEMA_PATH.read_bytes())},
        ],
    }, result)


def check_exact(args, pins=None):
    """Reconstruct a bound exact-pairs record using the existing rechecker."""
    paths = {name: getattr(args, name) for name in
             ("reference", "candidate", "statement", "expected_keys", "record", "report")}
    files = {role: _read_local(path) for role, path in paths.items()}
    if pins is not None and {role: digest(raw) for role, raw in files.items()} != pins:
        raise ValueError("raw replay inputs differ from independently pinned digests")
    result = recheck(files["record"], files["report"], files["reference"], files["candidate"],
                     expected_count=args.expected_count, statement=files["statement"],
                     claim_id=args.claim_id, claim_kind=args.claim_kind,
                     source_commit=args.source_commit, report_sha256=args.report_sha256,
                     expect_status=args.expect_status, expected_keys_bytes=files["expected_keys"])
    return envelope("replay-exact", "CONSISTENT", {
        "backend": "AXIOM exact-pairs recheck",
        "inputs": [{"role": role, "sha256": digest(raw)} for role, raw in files.items()],
    }, result)


PIN_ROLES = {
    "validate-bundle": {"bundle_manifest", "schema"},
    "replay-exact": {"reference", "candidate", "statement", "expected_keys", "record", "report"},
}


def read_pins(method, pins):
    result = {}
    for value in pins:
        role, sep, sha = value.partition("=")
        if not sep or role in result or not re.fullmatch(r"[0-9a-f]{64}", sha):
            raise ValueError("expected distinct --pin ROLE=SHA256 values")
        result[role] = sha
    if set(result) != PIN_ROLES[method]:
        raise ValueError("expected exactly the independently pinned roles: " +
                         ", ".join(sorted(PIN_ROLES[method])))
    return result


def provenance_hashes(report):
    return {entry["role"]: entry["sha256"] for entry in report["provenance"]["inputs"]}


def recheck_saved(args):
    """Compare a received envelope against independent pins and real backend replay."""
    pins = read_pins(args.method, args.pin)
    saved = validate_result_envelope(load_json(_read_local(args.compare_envelope)))
    if saved["method"] != args.method:
        raise ValueError("saved envelope method differs from explicitly requested method")
    if provenance_hashes(saved) != pins:
        raise ValueError("saved envelope differs from independently pinned digests")
    if args.method == "validate-bundle":
        if not args.expect_bundle_id:
            raise ValueError("--expect-bundle-id is required for saved bundle recheck")
        if digest(SCHEMA_PATH.read_bytes()) != pins["schema"]:
            raise ValueError("built-in schema differs from independently pinned digest")
        result = check_bundle(args.bundle, pins)
        if result["result"]["bundle_id"] != args.expect_bundle_id:
            raise ValueError("bundle ID differs from independent expectation")
    else:
        result = check_exact(args, pins)
    validate_result_envelope(result)
    if provenance_hashes(result) != pins:
        raise ValueError("recomputed provenance differs from independently pinned digests")
    if encoded(saved) != encoded(result):
        raise ValueError("saved envelope differs from independently recomputed result")
    return result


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
    bundle.add_argument("--expect-bundle-id")
    for command in (bundle, exact):
        command.add_argument("--compare-envelope", type=Path,
                             help="compare saved result to independent backend replay")
        command.add_argument("--pin", action="append", default=[], metavar="ROLE=SHA256",
                             help="independently reviewed artifact digest (repeat all roles)")
    args = parser.parse_args(argv)
    try:
        # Argparse rejects unknown methods before any artifact or backend runs.
        if args.compare_envelope is not None:
            result = recheck_saved(args)
        else:
            if args.pin or getattr(args, "expect_bundle_id", None) is not None:
                raise ValueError("--pin and --expect-bundle-id require --compare-envelope")
            result = check_bundle(args.bundle) if args.method == "validate-bundle" else check_exact(args)
        validate_result_envelope(result)
        serialized = json.dumps(result, indent=2, allow_nan=False)
    except (OSError, ValueError, TypeError, ValidationError, BundleValidationError, RecursionError) as exc:
        parser.error(f"local check failed: {exc}")
    print(serialized)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
