"""Validate AXIOM claim bundles without executing submitted code or proofs.

This validator checks schema conformance, reference consistency, safe evidence
paths, and SHA-256 integrity. It does not execute verifiers or establish truth.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from axiom.safe_read import open_regular
from axiom.timestamps import parse_timestamp, timestamp_order_key
from pathlib import Path, PurePosixPath
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

SCHEMA_PATH = Path(__file__).resolve().parent / "schemas" / "claim-bundle-0.1.schema.json"


class BundleValidationError(Exception):
    """Raised when a bundle is structurally or internally invalid."""


def _unique_fields(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise BundleValidationError("duplicate JSON field")
    return obj


def _read_json(path: Path, max_bytes: int | None = None, expected_sha256: str | None = None) -> tuple[Any, bytes]:
    try:
        if max_bytes is None:
            raw = path.read_bytes()
        else:
            with open_regular(path) as stream:
                raw = stream.read(max_bytes + 1)
            if len(raw) > max_bytes:
                raise BundleValidationError("bundle manifest exceeds local file size limit")
        if expected_sha256 is not None and hashlib.sha256(raw).hexdigest() != expected_sha256:
            raise BundleValidationError("bundle manifest differs from independently pinned digest")
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_fields), raw
    except (OSError, ValueError) as exc:
        raise BundleValidationError(f"cannot read JSON file {path}: {exc}") from exc


def _load_json(path: Path) -> Any:
    return _read_json(path)[0]


def _schema_errors(bundle: Any, schema_path: Path) -> list[str]:
    return _schema_errors_for(bundle, _load_json(schema_path))


def _schema_errors_for(bundle: Any, schema: Any) -> list[str]:
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    errors = sorted(validator.iter_errors(bundle), key=lambda error: list(map(str, error.absolute_path)))
    return [
        f"{'/'.join(map(str, error.absolute_path)) or '<root>'}: {error.message}"
        for error in errors
    ]


def _unique_ids(items: list[dict[str, Any]], field: str, label: str) -> set[str]:
    values = [item[field] for item in items]
    if len(values) != len(set(values)):
        raise BundleValidationError(f"duplicate {label} identifiers")
    return set(values)


def _safe_evidence_file(root: Path, relative_path: str) -> Path:
    candidate_path = PurePosixPath(relative_path)
    if candidate_path.is_absolute() or not candidate_path.parts:
        raise BundleValidationError(f"evidence path must be relative: {relative_path!r}")
    if any(part in ("", ".", "..") for part in candidate_path.parts):
        raise BundleValidationError(f"evidence path contains an unsafe component: {relative_path!r}")
    if "\\" in relative_path or ":" in candidate_path.parts[0]:
        raise BundleValidationError(f"evidence path is not a portable relative path: {relative_path!r}")

    current = root
    for part in candidate_path.parts:
        current = current / part
        if current.is_symlink():
            raise BundleValidationError(f"symlink evidence paths are not allowed: {relative_path!r}")
    try:
        resolved = current.resolve(strict=True)
        resolved.relative_to(root.resolve(strict=True))
    except (OSError, ValueError) as exc:
        raise BundleValidationError(f"evidence file is missing or escapes bundle root: {relative_path!r}") from exc
    if not resolved.is_file():
        raise BundleValidationError(f"evidence path is not a regular file: {relative_path!r}")
    return resolved


def validate_bundle(bundle_path: Path, schema_path: Path | None = None, *,
                    include_manifest_digest: bool = False,
                    max_manifest_bytes: int | None = None,
                    expected_manifest_sha256: str | None = None,
                    expected_builtin_schema_sha256: str | None = None,
                    include_builtin_schema_digest: bool = False) -> dict[str, Any]:
    """Validate a bundle directory and return an auditable summary."""
    bundle_path = bundle_path.resolve(strict=True)
    if not bundle_path.is_dir():
        raise BundleValidationError("bundle path must be a directory")
    manifest_path = bundle_path / "bundle.json"
    bundle, manifest_bytes = _read_json(manifest_path, max_manifest_bytes, expected_manifest_sha256)
    # A caller-supplied schema may constrain the contract, never relax it.
    schema, schema_bytes = _read_json(SCHEMA_PATH)
    schema_sha256 = hashlib.sha256(schema_bytes).hexdigest()
    if expected_builtin_schema_sha256 is not None and schema_sha256 != expected_builtin_schema_sha256:
        raise BundleValidationError("built-in schema differs from independently pinned digest")
    errors = _schema_errors_for(bundle, schema)
    if not errors and schema_path and schema_path != SCHEMA_PATH:
        errors = _schema_errors(bundle, schema_path)
    if errors:
        raise BundleValidationError("schema validation failed:\n- " + "\n- ".join(errors))

    try:
        parse_timestamp(bundle["created_at"])
    except ValueError as exc:
        raise BundleValidationError("invalid bundle created_at date-time") from exc

    claim_ids = _unique_ids(bundle["claims"], "claim_id", "claim")
    evidence_ids = _unique_ids(bundle["evidence"], "evidence_id", "evidence")
    _unique_ids(bundle["verifications"], "verification_id", "verification")

    claims = {item["claim_id"]: item for item in bundle["claims"]}
    for claim in claims.values():
        unknown = set(claim["evidence_refs"]) - evidence_ids
        if unknown:
            raise BundleValidationError(
                f"claim {claim['claim_id']} references unknown evidence: {sorted(unknown)}"
            )

    verified_artifacts = []
    evidence_by_id = {item["evidence_id"]: item for item in bundle["evidence"]}
    for evidence in evidence_by_id.values():
        path = _safe_evidence_file(bundle_path, evidence["path"])
        digest = hashlib.sha256()
        with open_regular(path) as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        actual = digest.hexdigest()
        if actual != evidence["sha256"]:
            raise BundleValidationError(
                f"SHA-256 mismatch for evidence {evidence['evidence_id']}: "
                f"expected {evidence['sha256']}, got {actual}"
            )
        verified_artifacts.append(evidence["evidence_id"])

    for verification in bundle["verifications"]:
        claim_ref = verification["claim_ref"]
        if claim_ref not in claim_ids:
            raise BundleValidationError(
                f"verification {verification['verification_id']} references unknown claim: {claim_ref}"
            )
        unknown = set(verification["evidence_refs"]) - evidence_ids
        if unknown:
            raise BundleValidationError(
                f"verification {verification['verification_id']} references unknown evidence: {sorted(unknown)}"
            )
        method, outcome = verification["method"], verification["outcome"]
        required_method = {"PROVED": "formal_proof", "TESTED": "test", "REPRODUCED": "reproduction"}.get(outcome)
        if required_method and method != required_method:
            raise BundleValidationError(
                f"verification {verification['verification_id']}: outcome {outcome} "
                f"requires method {required_method}, not {method}"
            )
        if outcome == "DISPROVED":
            ref = verification["refutation"]["evidence_ref"]
            claim = claims[claim_ref]
            if ref not in verification["evidence_refs"] or ref not in claim["evidence_refs"]:
                raise BundleValidationError("refutation must cite evidence linked to both claim and check")
            if verification["scope"] != claim["scope"] or verification["assumptions"] != claim["assumptions"]:
                raise BundleValidationError("refutation requires the exact claim scope and assumptions")
            if evidence_by_id[ref]["sha256"] == hashlib.sha256(b"").hexdigest():
                raise BundleValidationError("empty refutation evidence")
        try:
            start = timestamp_order_key(verification["started_at"])
            end = timestamp_order_key(verification["completed_at"])
        except ValueError as exc:
            raise BundleValidationError(
                f"verification {verification['verification_id']} contains an invalid date-time"
            ) from exc
        if start > end:
            raise BundleValidationError(
                f"verification {verification['verification_id']} completes before it starts"
            )

    result = {
        "valid": True,
        "format": bundle["format"],
        "bundle_id": bundle["bundle_id"],
        "claims": len(claim_ids),
        "evidence_files": len(verified_artifacts),
        "verifications": len(bundle["verifications"]),
        "verified_evidence_ids": sorted(verified_artifacts),
        "executed_untrusted_code": False,
        "proofs_executed": False,
        "truth_established": False,
    }
    if include_manifest_digest:
        result["manifest_sha256"] = hashlib.sha256(manifest_bytes).hexdigest()
    if include_builtin_schema_digest:
        result["builtin_schema_sha256"] = schema_sha256
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path, help="directory containing bundle.json and evidence files")
    parser.add_argument("--schema", type=Path, default=None, help="optional schema path")
    args = parser.parse_args(argv)
    try:
        report = validate_bundle(args.bundle, args.schema)
    except (BundleValidationError, OSError, ValueError) as exc:
        print(json.dumps({"valid": False, "error": str(exc)}, indent=2), file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
