"""Check an archived Lean record against local inputs and an independent claim binding."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from jsonschema import ValidationError

from axiom.backends.lean import _load_json, _validate_input_pins, _validate_pinnable_dependencies
from axiom.lean_record import export_record


def canonical(obj):
    # Compare JSON types too. Python alone equates False with 0.
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def recheck(record_bytes: bytes, report_bytes: bytes, project: Path, bindings_bytes: bytes,
            claim_id: str, *, source_commit=None, report_sha256=None,
            reconstructed_challenge: bytes | None = None,
            expected_project_manifest_sha256: str | None = None,
            expected_config_sha256: str | None = None):
    """Reconstruct the exported CVR without running Lean or importing project code."""
    _validate_input_pins(expected_project_manifest_sha256, expected_config_sha256)
    if project.is_symlink() or not project.is_dir():
        raise ValueError("expected a local project directory")
    bindings = _load_json(bindings_bytes.decode("utf-8"))
    if not isinstance(bindings, dict) or not isinstance(bindings.get(claim_id), dict):
        raise ValueError("claim has no reviewed binding")
    pin = bindings[claim_id]
    configs = pin.get("config_sha256")
    if (not isinstance(configs, list) or not configs
            or not all(isinstance(x, str) and re.fullmatch("[0-9a-f]{64}", x) for x in configs)):
        raise ValueError("expected a list of configuration digests")
    digest = hashlib.sha256(report_bytes).hexdigest()
    if report_sha256 is not None and report_sha256 != digest:
        raise ValueError("report differs from external digest")
    run = _load_json(report_bytes.decode("utf-8"))
    if expected_project_manifest_sha256 is not None:
        if (not isinstance(run, dict)
                or run.get("project_source_manifest_sha256") != expected_project_manifest_sha256):
            raise ValueError("project source manifest differs from external digest")
        config = run.get("comparator_config")
        if not isinstance(config, dict) or config.get("sha256") != expected_config_sha256:
            raise ValueError("active comparator configuration differs from external digest")
    record = _load_json(record_bytes.decode("utf-8"))
    # Reconstruction independently hashes the local project and binds the active
    # configuration to the report; a matching reported pin alone is insufficient.
    expected = export_record(report_bytes, project, claim_id, source_commit=source_commit)
    if expected_project_manifest_sha256 is not None:
        _validate_pinnable_dependencies(project, run["lake_manifest_sha256"])
    if expected["claim"]["statement_digest"] != pin.get("statement_digest"):
        raise ValueError("challenge differs from reviewed statement")
    if run["comparator_config"]["sha256"] not in configs:
        raise ValueError("active comparator configuration is not reviewed")
    if canonical(record) != canonical(expected):
        raise ValueError("record differs from reconstructed export")
    if reconstructed_challenge is not None:
        # export_record validated the path against the project manifest and module.
        challenge = project / run["comparator_config"]["challenge_source_path"]
        if (hashlib.sha256(reconstructed_challenge).hexdigest() != pin["statement_digest"]
                or reconstructed_challenge != challenge.read_bytes()):
            raise ValueError("reconstructed challenge differs from archived module")
    result = {
        "consistent": True,
        "record_id": expected["record_id"],
        "claim_id": claim_id,
        "recorded_status": expected["verification"]["status"],
        "external_report_digest_checked": report_sha256 is not None,
        "source_commit_field_checked": source_commit is not None,
        "proofs_executed": False,
        "producer_authenticated": False,
        "truth_established": False,
    }
    if reconstructed_challenge is not None:
        result["reconstructed_challenge_checked"] = True
    if expected_project_manifest_sha256 is not None:
        result["external_input_pins_checked"] = True
        result["external_input_pins"] = {
            "project_source_manifest_sha256": expected_project_manifest_sha256,
            "config_sha256": expected_config_sha256,
        }
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("project", type=Path)
    parser.add_argument("--bindings", type=Path, required=True, help="independently reviewed lean-bindings.json")
    parser.add_argument("--library-claim", required=True, help="expected claim ID")
    parser.add_argument("--source-commit", help="required for records that declare a producer commit")
    parser.add_argument("--report-sha256", help="expected raw report SHA-256 from an external manifest")
    parser.add_argument("--expected-project-manifest-sha256", help="independently reviewed project manifest SHA-256")
    parser.add_argument("--expected-config-sha256", help="independently reviewed active configuration SHA-256")
    parser.add_argument("--reconstructed-challenge", type=Path,
                        help="compare an independently generated Lean module byte for byte")
    parser.add_argument("--expect-status", choices=("ACCEPTED", "REJECTED", "INCONCLUSIVE"),
                        help="also require the recorded status to match this expectation")
    args = parser.parse_args(argv)
    try:
        result = recheck(args.record.read_bytes(), args.report.read_bytes(), args.project,
                         args.bindings.read_bytes(), args.library_claim,
                         source_commit=args.source_commit, report_sha256=args.report_sha256,
                         expected_project_manifest_sha256=args.expected_project_manifest_sha256,
                         expected_config_sha256=args.expected_config_sha256,
                         reconstructed_challenge=(args.reconstructed_challenge.read_bytes()
                                                  if args.reconstructed_challenge else None))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, ValidationError) as exc:
        parser.error(f"cannot recheck Lean record: {exc}")
    if args.expect_status and result["recorded_status"] != args.expect_status:
        parser.error(f"expected {args.expect_status}, recorded {result['recorded_status']}")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
