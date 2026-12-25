"""Portable exact-pairs execution and offline recheck of keyed-byte JSON inputs."""
import argparse
import json
from pathlib import Path
import re
import stat

from jsonschema import Draft202012Validator, ValidationError

from axiom.exact import SCHEMA, digest, encoded, run
from axiom.timestamps import timestamp_order_key

FORMAT = "AXIOM-KEYED-BYTES/0.1"
KEYS_FORMAT = "AXIOM-EXPECTED-KEYS/0.1"
PROJECTION = b"AXIOM-KEYED-BYTES/0.1: unique nonempty string keys; lowercase nonempty even-length hex decoded to bytes; no normalization"
MAX_FILE_BYTES = 16 * 1024 * 1024
CLAIM_KINDS = ("axiom_claim", "library_entity", "uri")


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON member: {key!r}")
        result[key] = value
    return result


def _invalid_constant(value):
    raise ValueError(f"invalid JSON constant: {value}")


def load_json(raw):
    if len(raw) > MAX_FILE_BYTES:
        raise ValueError("JSON exceeds local file size limit")
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object,
                          parse_constant=_invalid_constant)
    except RecursionError as exc:
        raise ValueError("JSON nesting exceeds parser limit") from exc


def parse_rows(raw):
    """Parse only the versioned projection format, with no executable recipe."""
    document = load_json(raw)
    if (not isinstance(document, dict) or set(document) != {"format", "rows"}
            or document["format"] != FORMAT or not isinstance(document["rows"], list)):
        raise ValueError("expected AXIOM-KEYED-BYTES/0.1 with a rows array")
    result, keys = [], set()
    for row in document["rows"]:
        if not isinstance(row, dict) or set(row) != {"key", "hex"}:
            raise ValueError("expected each row to contain exactly key and hex")
        key, value = row["key"], row["hex"]
        if not isinstance(key, str) or not key.strip() or key in keys:
            raise ValueError("expected unique nonempty observation keys")
        key.encode("utf-8")  # reject escaped lone surrogates
        if not isinstance(value, str) or re.fullmatch(r"(?:[0-9a-f]{2})+", value) is None:
            raise ValueError("expected nonempty lowercase hexadecimal observation bytes")
        keys.add(key)
        result.append((key, bytes.fromhex(value)))
    return result


def parse_expected_keys(raw):
    """Parse a separately reviewed, non-executable comparison-design artifact."""
    document = load_json(raw)
    if (not isinstance(document, dict) or set(document) != {"format", "keys"}
            or document["format"] != KEYS_FORMAT or not isinstance(document["keys"], list)):
        raise ValueError("expected AXIOM-EXPECTED-KEYS/0.1 with a keys array")
    keys = set()
    for key in document["keys"]:
        if not isinstance(key, str) or not key.strip() or key in keys:
            raise ValueError("expected unique nonempty manifest keys")
        key.encode("utf-8")
        keys.add(key)
    if not keys:
        raise ValueError("expected a nonempty key manifest")
    return keys


def execute(reference_bytes, candidate_bytes, *, expected_count, statement, claim_id,
            claim_kind="axiom_claim", source_commit=None, expected_keys_bytes=None):
    """Bind the inferred keyed projections to their exact archived file bytes."""
    if len(statement) > MAX_FILE_BYTES:
        raise ValueError("statement exceeds local file size limit")
    if claim_kind not in CLAIM_KINDS:
        raise ValueError("unsupported claim reference kind")
    left, right = parse_rows(reference_bytes), parse_rows(candidate_bytes)
    if expected_keys_bytes is not None:
        keys = parse_expected_keys(expected_keys_bytes)
        if len(keys) != expected_count:
            raise ValueError("key manifest differs from expected observation count")
        if {key for key, _ in left} != keys or {key for key, _ in right} != keys:
            raise ValueError("observations differ from expected key manifest")
    record, report = run(left, right, expected_count=expected_count, statement=statement,
                         claim_id=claim_id, projection=PROJECTION,
                         reference_bytes=reference_bytes, candidate_bytes=candidate_bytes,
                         claim_kind=claim_kind, source_commit=source_commit)
    if expected_keys_bytes is not None:
        # Keep the CVR schema and exact report format compatible with unbound
        # records. The additional configuration binds the reviewed raw bytes.
        record["verification"]["configuration"].append({
            "path": "expected-keys.json", "sha256": digest(expected_keys_bytes)})
        record["trust_assumptions"].append(
            "The supplied expected-key manifest requires separate review of sample design.")
        del record["record_id"]
        record["record_id"] = "cvr:exact:" + digest(encoded(record))
        Draft202012Validator(json.loads(SCHEMA.read_bytes())).validate(record)
    # Even small UTF-8 inputs can expand substantially when their keys are
    # escaped in the deterministic ASCII JSON report/record. Never produce
    # an archive that this CLI's own bounded replay cannot read.
    if len(report) > MAX_FILE_BYTES:
        raise ValueError("generated report exceeds local file size limit")
    if len(encoded(record)) > MAX_FILE_BYTES:
        raise ValueError("generated record exceeds local file size limit")
    return record, report


def recheck(record_bytes, report_bytes, reference_bytes, candidate_bytes, *,
            expected_count, statement, claim_id, claim_kind="axiom_claim",
            source_commit=None, report_sha256=None, expect_status=None,
            expected_keys_bytes=None):
    """Independently recompute the comparison; recorded times are not authenticated."""
    if len(report_bytes) > MAX_FILE_BYTES:
        raise ValueError("report exceeds local file size limit")
    record = load_json(record_bytes)
    Draft202012Validator(json.loads(SCHEMA.read_bytes())).validate(record)
    if report_sha256 is not None and digest(report_bytes) != report_sha256:
        raise ValueError("report differs from external digest")
    expected, computed_report = execute(
        reference_bytes, candidate_bytes, expected_count=expected_count,
        statement=statement, claim_id=claim_id, claim_kind=claim_kind,
        source_commit=source_commit, expected_keys_bytes=expected_keys_bytes)
    if report_bytes != computed_report:
        raise ValueError("report differs from recomputed exact comparison")
    # Time fields are historical claims: validate consistency, do not pretend
    # to reconstruct the historical wall-clock execution.
    verification = record["verification"]
    start, end = verification["started_at"], verification["completed_at"]
    if timestamp_order_key(start) > timestamp_order_key(end) or record["created_at"] != end:
        raise ValueError("inconsistent recorded timestamps")
    expected["verification"]["started_at"] = start
    expected["verification"]["completed_at"] = end
    expected["created_at"] = end
    del expected["record_id"]
    expected["record_id"] = "cvr:exact:" + digest(encoded(expected))
    if encoded(record) != encoded(expected):
        raise ValueError("record differs from reconstructed exact export")
    status = expected["verification"]["status"]
    if expect_status is not None and status != expect_status:
        raise ValueError(f"expected {expect_status}, recorded {status}")
    return {
        "consistent": True,
        "record_id": expected["record_id"],
        "claim_id": claim_id,
        "recorded_status": status,
        "comparison_recomputed": True,
        "expected_keyset_checked": expected_keys_bytes is not None,
        "expected_keys_sha256": (digest(expected_keys_bytes)
                                 if expected_keys_bytes is not None else None),
        "external_report_digest_checked": report_sha256 is not None,
        "source_commit_field_checked": source_commit is not None,
        "proofs_executed": False,
        "producer_authenticated": False,
        "truth_established": False,
    }


def _read_local(path):
    if path.is_symlink() or not stat.S_ISREG(path.stat().st_mode):
        raise ValueError("expected a regular local artifact file")
    with path.open("rb") as stream:
        data = stream.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise ValueError("artifact exceeds local file size limit")
    return data


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("run", "recheck"):
        sub = commands.add_parser(name)
        sub.add_argument("reference", type=Path)
        sub.add_argument("candidate", type=Path)
        sub.add_argument("--statement", type=Path, required=True,
                         help="exact independently reviewed statement bytes")
        sub.add_argument("--claim-id", required=True)
        sub.add_argument("--claim-kind", choices=CLAIM_KINDS, default="axiom_claim")
        sub.add_argument("--expected-count", type=int, required=True,
                         help="independently known comparison count")
        sub.add_argument("--expected-keys", type=Path,
                         help="separately reviewed AXIOM-EXPECTED-KEYS/0.1 artifact; required for recheck of bound records")
        sub.add_argument("--source-commit",
                         help="declared producer revision; use a separately trusted value on recheck")
    run_parser = commands.choices["run"]
    run_parser.add_argument("--output-dir", type=Path, required=True,
                            help="new directory for record.json and report.json")
    recheck_parser = commands.choices["recheck"]
    recheck_parser.add_argument("--record", type=Path, required=True)
    recheck_parser.add_argument("--report", type=Path, required=True)
    recheck_parser.add_argument("--report-sha256")
    recheck_parser.add_argument("--expect-status", choices=("ACCEPTED", "REJECTED"))
    args = parser.parse_args(argv)
    try:
        left, right = _read_local(args.reference), _read_local(args.candidate)
        options = dict(statement=_read_local(args.statement), claim_id=args.claim_id,
                       claim_kind=args.claim_kind, expected_count=args.expected_count,
                       source_commit=args.source_commit,
                       expected_keys_bytes=(_read_local(args.expected_keys)
                                            if args.expected_keys is not None else None))
        if args.command == "run":
            record, report = execute(left, right, **options)
            args.output_dir.mkdir(exist_ok=False)
            (args.output_dir / "report.json").write_bytes(report)
            (args.output_dir / "record.json").write_bytes(encoded(record))
            print(json.dumps({"record_id": record["record_id"],
                              "status": record["verification"]["status"],
                              "expected_keyset_checked": args.expected_keys is not None}))
        else:
            result = recheck(_read_local(args.record), _read_local(args.report), left, right,
                             report_sha256=args.report_sha256,
                             expect_status=args.expect_status, **options)
            print(json.dumps(result, indent=2))
    except (OSError, ValueError, TypeError, ValidationError) as exc:
        parser.error(f"exact-pairs {args.command} failed: {exc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
