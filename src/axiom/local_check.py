"""Explicit, read-only routing for two local AXIOM checks."""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

from jsonschema import Draft202012Validator, ValidationError

from axiom import __version__
from axiom.backends.z3 import MAX_INPUT_BYTES
from axiom.finite_check import FINITE_SCHEMA, check_assertion
from axiom.safe_read import open_regular
from axiom.exact import digest, encoded
from axiom.exact_cli import CLAIM_KINDS, MAX_FILE_BYTES, _read_local, load_json, recheck
from axiom.validate import BundleValidationError, SCHEMA_PATH, validate_bundle

FORMAT = "AXIOM-LOCAL-CHECK/0.1"
RESULT_SCHEMA = SCHEMA_PATH.with_name("local-check-0.1.schema.json")
FINITE_FORMAT = "AXIOM-LOCAL-CHECK/0.2"
FINITE_RESULT_SCHEMA = SCHEMA_PATH.with_name("local-check-0.2.schema.json")
FINITE_REPLAY_FORMAT = "AXIOM-LOCAL-CHECK/0.3"
FINITE_REPLAY_SCHEMA = SCHEMA_PATH.with_name("local-check-0.3.schema.json")
RATIONAL_REPLAY_FORMAT = "AXIOM-LOCAL-CHECK/0.4"
RATIONAL_REPLAY_SCHEMA = SCHEMA_PATH.with_name("local-check-0.4.schema.json")
POLYNOMIAL_REPLAY_FORMAT = "AXIOM-LOCAL-CHECK/0.5"
POLYNOMIAL_REPLAY_SCHEMA = SCHEMA_PATH.with_name("local-check-0.5.schema.json")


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
    if isinstance(report, dict) and report.get("format") == "AXIOM-FORMAL-CHECK/0.1":
        from axiom.formal_plan import validate_envelope
        return validate_envelope(report)
    schema_path = RESULT_SCHEMA
    if isinstance(report, dict):
        if report.get("format") == FINITE_FORMAT:
            schema_path = FINITE_RESULT_SCHEMA
        elif report.get("format") == FINITE_REPLAY_FORMAT:
            schema_path = FINITE_REPLAY_SCHEMA
        elif report.get("format") == RATIONAL_REPLAY_FORMAT:
            schema_path = RATIONAL_REPLAY_SCHEMA
        elif report.get("format") == POLYNOMIAL_REPLAY_FORMAT:
            schema_path = POLYNOMIAL_REPLAY_SCHEMA
    schema = json.loads(schema_path.read_bytes())
    Draft202012Validator(schema).validate(report)
    hashes = {item["role"]: item["sha256"]
              for item in report["provenance"]["inputs"]}
    result = report["result"]
    if report["method"] in ("replay-rational-record", "replay-polynomial-record"):
        if (any(hashes[role] != result[role + "_sha256"] for role in
                ("assertion", "schema", "result_schema", "record", "report"))
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]*", result["claim_id"])
                or result["source_commit_field_checked"] != (result["claimed_source_commit"] is not None)):
            raise ValueError("polynomial CVR replay identity or provenance mismatch" if report["method"] == "replay-polynomial-record" else "rational CVR replay identity or provenance mismatch")
    elif report["method"] == "replay-finite-record":
        if (any(hashes[role] != result[role + "_sha256"] for role in
                ("assertion", "schema", "envelope_schema", "record", "report"))
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]*", result["claim_id"])
                or result["source_commit_field_checked"] != (result["claimed_source_commit"] is not None)):
            raise ValueError("finite CVR replay identity or provenance mismatch")
    elif report["method"] == "check-finite":
        counts = result["counts"]
        status = result["status"]
        witness = result["counterexample"]
        if (hashes["assertion"] != result["assertion_sha256"] or hashes["schema"] != result["schema_sha256"]
                or report["status"] != status or result["backend"]["producer_version"] != report["producer"]["version"]
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]*", result["claim_id"])
                or any(type(v) is not int for v in counts.values())
                or counts["applicable"] > counts["domain"]
                or counts["applicable"] != counts["satisfying"] + counts["violating"]
                or status != ("REJECTED" if counts["violating"] else "ACCEPTED" if counts["applicable"] else "INCONCLUSIVE")
                or (witness is None) != (status != "REJECTED")
                or result["formal_assertion_established"] != (status == "ACCEPTED")):
            raise ValueError("finite outcome, counts, identity or provenance mismatch")
        if witness is not None and (any(type(v) is not int or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", k)
                                        for k, v in witness["assignment"].items())
                                    or any(type(v) is not int for v in witness["assumption_lhs"])
                                    or type(witness["conclusion_lhs"]) is not int):
            raise ValueError("finite witness must contain exact integer values")
    elif report["method"] == "validate-bundle":
        if hashes["bundle_manifest"] != result["manifest_sha256"]:
            raise ValueError("manifest digest differs between result and provenance")
        if result["evidence_files"] != len(result["verified_evidence_ids"]):
            raise ValueError("verified evidence count differs from result IDs")
    elif report["method"] == "check-smt2":
        if (hashes["smt2"] != result["input_sha256"] or report["status"] != result["status"] or
                result["status"] != result["expected_status"] or
                result["wall_timeout_ms"] != result["timeout_ms"] + 5000):
            raise ValueError("SMT input digest or status differs from envelope")
    elif hashes["expected_keys"] != result["expected_keys_sha256"]:
        raise ValueError("expected key manifest digest differs between result and provenance")
    return report


def check_finite(args):
    """Run the exact finite backend under reviewed assertion, schema and claim pins."""
    if not re.fullmatch(r"[a-f0-9]{64}", args.schema_sha256):
        raise ValueError("expected lowercase SHA-256 schema pin")
    if digest(FINITE_SCHEMA.read_bytes()) != args.schema_sha256:
        raise ValueError("finite assertion schema differs from independent pin")
    if args.expect_status not in ("ACCEPTED", "REJECTED", "INCONCLUSIVE"):
        raise ValueError("explicit finite outcome expectation required")
    result = check_assertion(args.assertion, args.input_sha256, args.expect_status)
    if result["schema_sha256"] != args.schema_sha256 or result["claim_id"] != args.claim_id:
        raise ValueError("finite schema or claim identity differs from independent expectation")
    report = envelope("check-finite", result["status"], {
        "backend": "AXIOM finite integer enumeration",
        "inputs": [{"role": "assertion", "sha256": args.input_sha256},
                   {"role": "schema", "sha256": args.schema_sha256}],
    }, result)
    report["format"] = FINITE_FORMAT
    return validate_result_envelope(report)


def recheck_saved_finite(args):
    saved = validate_result_envelope(load_json(_read_local(args.compare_envelope)))
    if saved["method"] != "check-finite":
        raise ValueError("saved envelope method differs from explicitly requested method")
    actual = check_finite(args)
    if encoded(saved) != encoded(actual):
        raise ValueError("saved finite envelope differs from independently recomputed result")
    return actual


def check_finite_record(args):
    """Actually replay a portable finite CVR and preserve its recorded outcome."""
    from axiom.finite_record import recheck as replay_record
    result = replay_record(args, _read_local(args.record), _read_local(args.report))
    if result["recorded_status"] != args.expect_status:
        raise ValueError("finite CVR outcome differs from independent expectation")
    result["claim_kind"] = args.claim_kind
    result["claimed_source_commit"] = args.source_commit
    report = envelope("replay-finite-record", "CONSISTENT", {
        "backend": "AXIOM finite CVR replay",
        "inputs": [{"role": role, "sha256": result[role + "_sha256"]}
                   for role in ("assertion", "schema", "envelope_schema", "record", "report")],
    }, result)
    report["format"] = FINITE_REPLAY_FORMAT
    return validate_result_envelope(report)


def recheck_saved_finite_record(args):
    saved = validate_result_envelope(load_json(_read_local(args.compare_envelope)))
    if saved["method"] != "replay-finite-record":
        raise ValueError("saved envelope method differs from explicitly requested method")
    actual = check_finite_record(args)
    if encoded(saved) != encoded(actual):
        raise ValueError("saved finite CVR replay envelope differs from independently recomputed result")
    return actual


def check_rational_record(args):
    """Actually replay a portable rational CVR, retaining its recorded outcome."""
    from axiom.rational_record import recheck as replay_record
    result = replay_record(args, _read_local(args.record), _read_local(args.report))
    if result["recorded_status"] != args.expect_status:
        raise ValueError("rational CVR outcome differs from independent expectation")
    result["claim_kind"] = args.claim_kind
    result["claimed_source_commit"] = args.source_commit
    report = envelope("replay-rational-record", "CONSISTENT", {
        "backend": "AXIOM rational CVR replay",
        "inputs": [{"role": role, "sha256": result[role + "_sha256"]}
                   for role in ("assertion", "schema", "result_schema", "record", "report")],
    }, result)
    report["format"] = RATIONAL_REPLAY_FORMAT
    return validate_result_envelope(report)


def recheck_saved_rational_record(args):
    saved = validate_result_envelope(load_json(_read_local(args.compare_envelope)))
    if saved["method"] != "replay-rational-record":
        raise ValueError("saved envelope method differs from explicitly requested method")
    actual = check_rational_record(args)
    if encoded(saved) != encoded(actual):
        raise ValueError("saved rational CVR replay envelope differs from independently recomputed result")
    return actual


def check_polynomial_record(args):
    """Actually replay a portable polynomial CVR, retaining its recorded outcome."""
    from axiom.polynomial_record import recheck as replay_record
    result = replay_record(args, _read_local(args.record), _read_local(args.report))
    if result["recorded_status"] != args.expect_status:
        raise ValueError("polynomial CVR outcome differs from independent expectation")
    result["claim_kind"] = args.claim_kind
    result["claimed_source_commit"] = args.source_commit
    report = envelope("replay-polynomial-record", "CONSISTENT", {
        "backend": "AXIOM polynomial CVR replay",
        "inputs": [{"role": role, "sha256": result[role + "_sha256"]}
                   for role in ("assertion", "schema", "result_schema", "record", "report")],
    }, result)
    report["format"] = POLYNOMIAL_REPLAY_FORMAT
    return validate_result_envelope(report)


def recheck_saved_polynomial_record(args):
    saved = validate_result_envelope(load_json(_read_local(args.compare_envelope)))
    if saved["method"] != "replay-polynomial-record":
        raise ValueError("saved envelope method differs from explicitly requested method")
    actual = check_polynomial_record(args)
    if encoded(saved) != encoded(actual):
        raise ValueError("saved polynomial CVR replay envelope differs from independently recomputed result")
    return actual


def check_bundle(bundle, pins=None):
    """Validate bundle structure and evidence; preserve exact manifest digest."""
    bundle = Path(bundle)
    manifest = bundle / "bundle.json"
    if bundle.is_symlink() or manifest.is_symlink() or not manifest.is_file():
        raise ValueError("expected local bundle directory with a regular manifest")
    result = validate_bundle(bundle, include_manifest_digest=True,
                             max_manifest_bytes=MAX_FILE_BYTES,
                             expected_manifest_sha256=pins["bundle_manifest"] if pins else None,
                             expected_builtin_schema_sha256=pins["schema"] if pins else None,
                             include_builtin_schema_digest=True)
    schema_sha256 = result.pop("builtin_schema_sha256")
    return envelope("validate-bundle", "VALIDATED", {
        "backend": "AXIOM claim bundle validator",
        "inputs": [
            {"role": "bundle_manifest", "sha256": result["manifest_sha256"]},
            {"role": "schema", "sha256": schema_sha256},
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


def check_smt(args):
    """Run only the existing Z3 adapter in a fixed bounded-time worker."""
    version = getattr(args, "expect_solver_version", None)
    if version is not None and not re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,3}", version):
        raise ValueError("expected numeric Z3 version (for example 4.16.0)")
    if not 1 <= args.timeout_ms <= 60_000:
        raise ValueError("timeout must be 1..60000 ms")
    if not re.fullmatch(r"[0-9a-f]{64}", args.input_sha256):
        raise ValueError("expected lowercase SHA-256 pin")
    with open_regular(args.smt2) as stream:
        raw = stream.read(MAX_INPUT_BYTES + 1)
    if len(raw) > MAX_INPUT_BYTES or not raw.strip():
        raise ValueError("expected nonempty SMT-LIB within 1000000-byte limit")
    if digest(raw) != args.input_sha256:
        raise ValueError("SMT-LIB input differs from independently pinned digest")
    wall_ms = args.timeout_ms + 5000
    try:
        worker = subprocess.run([sys.executable, "-m", "axiom.smt_worker", str(args.timeout_ms)],
                                input=raw, capture_output=True, timeout=wall_ms / 1000)
    except subprocess.TimeoutExpired as exc:
        raise ValueError("SMT worker exceeded wall-clock limit; no solver result") from exc
    if worker.returncode != 0:
        raise ValueError("SMT worker failed: " + worker.stderr[:2048].decode("utf-8", "replace"))
    result = load_json(worker.stdout)
    expected_version = getattr(args, "expect_solver_version", None)
    if expected_version is not None and result["backend_version"] != expected_version:
        raise ValueError("actual solver version differs from independent expectation")
    if result["status"] != args.expect_status:
        raise ValueError(f"SMT runtime status {result['status']} differs from expected {args.expect_status}; no matching result")
    if (result["input_sha256"] != args.input_sha256 or result["input_bytes"] != len(raw)
            or result["timeout_ms"] != args.timeout_ms):
        raise ValueError("SMT worker result differs from input pin or timeout")
    result["wall_timeout_ms"] = wall_ms
    result["expected_status"] = args.expect_status
    return envelope("check-smt2", result["status"], {
        "backend": "AXIOM Z3 SMT-LIB check",
        "inputs": [{"role": "smt2", "sha256": args.input_sha256}],
    }, result)


def recheck_saved_smt(args):
    """Repeat one SAT/UNSAT result under independently declared local settings."""
    if not args.expect_solver_version:
        raise ValueError("--expect-solver-version is required for saved SMT replay")
    if args.expect_status == "UNKNOWN":
        raise ValueError("UNKNOWN is timing-sensitive and ineligible for saved SMT replay")
    saved = validate_result_envelope(load_json(_read_local(args.compare_envelope)))
    if saved["method"] != "check-smt2":
        raise ValueError("saved envelope method differs from explicitly requested method")
    if saved["status"] == "UNKNOWN":
        raise ValueError("saved UNKNOWN is timing-sensitive and ineligible for replay")
    result = saved["result"]
    if (saved["status"] != args.expect_status
            or result["input_sha256"] != args.input_sha256
            or result["timeout_ms"] != args.timeout_ms
            or result["backend_version"] != args.expect_solver_version):
        raise ValueError("saved SMT result differs from independently declared input, status, timeout or solver version")
    actual = validate_result_envelope(check_smt(args))
    if encoded(saved) != encoded(actual):
        raise ValueError("saved SMT envelope differs from independently recomputed result")
    return actual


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
    smt = methods.add_parser("check-smt2", help="check one pinned local SMT-LIB assertion context")
    smt.add_argument("smt2", type=Path)
    smt.add_argument("--input-sha256", required=True)
    smt.add_argument("--timeout-ms", required=True, type=int)
    smt.add_argument("--expect-status", required=True, choices=("SAT", "UNSAT", "UNKNOWN"))
    smt.add_argument("--expect-solver-version", help="independently expected Z3 version; required for saved replay")
    smt.add_argument("--compare-envelope", type=Path,
                     help="compare saved SAT/UNSAT result to independent local recomputation")
    finite = methods.add_parser("check-finite", help="check a pinned finite integer assertion")
    finite.add_argument("assertion", type=Path)
    finite.add_argument("--input-sha256", required=True)
    finite.add_argument("--schema-sha256", required=True)
    finite.add_argument("--claim-id", required=True)
    finite.add_argument("--expect-status", required=True, choices=("ACCEPTED", "REJECTED", "INCONCLUSIVE"))
    finite.add_argument("--compare-envelope", type=Path)
    archive = methods.add_parser("replay-finite-record", help="replay a pinned portable finite CVR")
    archive.add_argument("assertion", type=Path)
    for pin_name in ("input-sha256", "schema-sha256", "envelope-schema-sha256", "record-sha256", "report-sha256"):
        archive.add_argument("--" + pin_name, required=True)
    archive.add_argument("--record", type=Path, required=True)
    archive.add_argument("--report", type=Path, required=True)
    archive.add_argument("--claim-id", required=True)
    archive.add_argument("--claim-kind", choices=CLAIM_KINDS, default="axiom_claim")
    archive.add_argument("--source-commit")
    archive.add_argument("--expect-status", required=True, choices=("ACCEPTED", "REJECTED", "INCONCLUSIVE"))
    archive.add_argument("--compare-envelope", type=Path)
    rational_archive = methods.add_parser("replay-rational-record", help="replay a pinned portable rational CVR")
    rational_archive.add_argument("assertion", type=Path)
    for pin_name in ("input-sha256", "schema-sha256", "result-schema-sha256", "record-sha256", "report-sha256"):
        rational_archive.add_argument("--" + pin_name, required=True)
    rational_archive.add_argument("--record", type=Path, required=True)
    rational_archive.add_argument("--report", type=Path, required=True)
    rational_archive.add_argument("--claim-id", required=True)
    rational_archive.add_argument("--claim-kind", choices=CLAIM_KINDS, default="axiom_claim")
    rational_archive.add_argument("--source-commit")
    rational_archive.add_argument("--expect-status", required=True, choices=("ACCEPTED", "REJECTED", "INCONCLUSIVE"))
    rational_archive.add_argument("--compare-envelope", type=Path)
    polynomial_archive = methods.add_parser("replay-polynomial-record", help="replay a pinned portable polynomial CVR")
    polynomial_archive.add_argument("assertion", type=Path)
    for pin_name in ("input-sha256", "schema-sha256", "result-schema-sha256", "record-sha256", "report-sha256"):
        polynomial_archive.add_argument("--" + pin_name, required=True)
    polynomial_archive.add_argument("--record", type=Path, required=True)
    polynomial_archive.add_argument("--report", type=Path, required=True)
    polynomial_archive.add_argument("--claim-id", required=True)
    polynomial_archive.add_argument("--claim-kind", choices=CLAIM_KINDS, default="axiom_claim")
    polynomial_archive.add_argument("--source-commit")
    polynomial_archive.add_argument("--expect-status", required=True, choices=("ACCEPTED", "REJECTED", "INCONCLUSIVE"))
    polynomial_archive.add_argument("--compare-envelope", type=Path)
    args = parser.parse_args(argv)
    try:
        # Argparse rejects unknown methods before any artifact or backend runs.
        if args.method == "replay-polynomial-record":
            result = recheck_saved_polynomial_record(args) if args.compare_envelope is not None else check_polynomial_record(args)
        elif args.method == "replay-rational-record":
            result = recheck_saved_rational_record(args) if args.compare_envelope is not None else check_rational_record(args)
        elif args.method == "replay-finite-record":
            result = recheck_saved_finite_record(args) if args.compare_envelope is not None else check_finite_record(args)
        elif args.method == "check-finite":
            result = recheck_saved_finite(args) if args.compare_envelope is not None else check_finite(args)
        elif args.method == "check-smt2":
            result = recheck_saved_smt(args) if args.compare_envelope is not None else check_smt(args)
        elif args.compare_envelope is not None:
            result = recheck_saved(args)
        else:
            if args.pin or getattr(args, "expect_bundle_id", None) is not None:
                raise ValueError("--pin and --expect-bundle-id require --compare-envelope")
            result = check_bundle(args.bundle) if args.method == "validate-bundle" else check_exact(args)
        validate_result_envelope(result)
        serialized = json.dumps(result, indent=2, allow_nan=False)
    except (OSError, ValueError, TypeError, KeyError, ValidationError, BundleValidationError, RecursionError) as exc:
        parser.error(f"local check failed: {exc}")
    print(serialized)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
