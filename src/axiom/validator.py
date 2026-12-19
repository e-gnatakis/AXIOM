"""Structural and artifact-integrity validator for AXIOM package v0.1."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "axiom.package/0.1"
STATUSES = {"PROVED", "DISPROVED", "TESTED", "REPRODUCED", "PARTIALLY_VERIFIED", "INCONCLUSIVE", "UNSUPPORTED"}
EVIDENCE_KINDS = {"formal_proof", "test", "reproduction", "source", "dataset", "review"}
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
SHA256_RE = re.compile(r"^[a-f0-9]{64}$")


class PackageError(ValueError):
    """Raised when an AXIOM package is malformed or internally inconsistent."""


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise PackageError(message)


def validate_package(data: Any, package_dir: Path | None = None, verify_artifacts: bool = True) -> dict[str, Any]:
    """Validate a parsed package. Returns a machine-readable validation report."""
    _require(isinstance(data, dict), "package must be a JSON object")
    _require(data.get("format") == SCHEMA_VERSION, f"format must equal {SCHEMA_VERSION!r}")
    claim = data.get("claim")
    _require(isinstance(claim, dict), "claim must be an object")
    for key in ("id", "statement", "scope"):
        _require(isinstance(claim.get(key), str) and bool(claim[key].strip()), f"claim.{key} must be a non-empty string")
    _require(ID_RE.fullmatch(claim["id"]) is not None, "claim.id has invalid characters")

    for field in ("assumptions", "limitations"):
        values = data.get(field, [])
        _require(isinstance(values, list) and all(isinstance(x, str) and x.strip() for x in values),
                 f"{field} must be an array of non-empty strings")

    evidence = data.get("evidence")
    _require(isinstance(evidence, list), "evidence must be an array")
    evidence_ids: set[str] = set()
    for i, item in enumerate(evidence):
        _require(isinstance(item, dict), f"evidence[{i}] must be an object")
        eid, kind = item.get("id"), item.get("kind")
        _require(isinstance(eid, str) and ID_RE.fullmatch(eid) is not None, f"evidence[{i}].id is invalid")
        _require(eid not in evidence_ids, f"duplicate evidence id: {eid}")
        evidence_ids.add(eid)
        _require(kind in EVIDENCE_KINDS, f"evidence[{i}].kind is unsupported")
        _require(isinstance(item.get("description"), str) and item["description"].strip(),
                 f"evidence[{i}].description must be non-empty")
        if kind == "formal_proof":
            _require(isinstance(item.get("backend"), str) and item["backend"].strip(),
                     f"evidence[{i}] formal_proof requires backend")
        if kind in {"test", "reproduction"}:
            _require(item.get("outcome") in {"passed", "failed", "inconclusive"},
                     f"evidence[{i}] {kind} requires a valid outcome")

    results = data.get("results")
    _require(isinstance(results, dict), "results must be an object")
    status = results.get("status")
    _require(status in STATUSES, f"results.status must be one of {sorted(STATUSES)}")
    refs = results.get("evidence_refs", [])
    _require(isinstance(refs, list) and all(isinstance(x, str) for x in refs),
             "results.evidence_refs must be an array of strings")
    _require(len(refs) == len(set(refs)), "results.evidence_refs contains duplicates")
    missing = sorted(set(refs) - evidence_ids)
    _require(not missing, f"results reference unknown evidence ids: {missing}")
    referenced = [item for item in evidence if item["id"] in refs]
    kinds = {item["kind"] for item in referenced}
    if status == "PROVED":
        _require("formal_proof" in kinds, "PROVED requires referenced formal_proof evidence")
    if status == "TESTED":
        tests = [x for x in referenced if x["kind"] == "test"]
        _require(bool(tests) and all(x.get("outcome") == "passed" for x in tests),
                 "TESTED requires all referenced test evidence to have passed")
    if status == "REPRODUCED":
        reproductions = [x for x in referenced if x["kind"] == "reproduction"]
        _require(bool(reproductions) and all(x.get("outcome") == "passed" for x in reproductions),
                 "REPRODUCED requires all referenced reproduction evidence to have passed")
    if status == "DISPROVED":
        _require(any(x["kind"] in {"formal_proof", "test", "reproduction"} and
                     (x.get("outcome") == "failed" or x.get("conclusion") == "counterexample")
                     for x in referenced), "DISPROVED requires referenced failing evidence or a counterexample")

    artifacts = data.get("artifacts", [])
    _require(isinstance(artifacts, list), "artifacts must be an array")
    artifact_reports = []
    for i, artifact in enumerate(artifacts):
        _require(isinstance(artifact, dict), f"artifacts[{i}] must be an object")
        path_text, digest = artifact.get("path"), artifact.get("sha256")
        _require(isinstance(path_text, str) and path_text.strip(), f"artifacts[{i}].path is required")
        _require(isinstance(digest, str) and SHA256_RE.fullmatch(digest) is not None,
                 f"artifacts[{i}].sha256 must be lowercase SHA-256 hex")
        rel = Path(path_text)
        _require(not rel.is_absolute() and ".." not in rel.parts,
                 f"artifacts[{i}].path must stay inside the package directory")
        report = {"path": path_text, "expected_sha256": digest, "verified": None}
        if verify_artifacts and package_dir is not None:
            base = package_dir.resolve()
            candidate = (package_dir / rel).resolve()
            _require(candidate == base or base in candidate.parents,
                     f"artifacts[{i}].path escapes package directory")
            _require(candidate.is_file(), f"artifact file not found: {path_text}")
            actual = hashlib.sha256(candidate.read_bytes()).hexdigest()
            _require(actual == digest, f"artifact SHA-256 mismatch: {path_text}")
            report.update(actual_sha256=actual, verified=True)
        artifact_reports.append(report)
    return {
        "valid": True, "format": SCHEMA_VERSION, "claim_id": claim["id"],
        "declared_status": status, "evidence_count": len(evidence),
        "referenced_evidence_count": len(refs), "artifact_checks": artifact_reports,
        "notice": "Structural validation is not proof of the claim's truth.",
    }


def validate_file(path: str | Path, verify_artifacts: bool = True) -> dict[str, Any]:
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PackageError(f"cannot read package JSON: {exc}") from exc
    return validate_package(data, path.parent, verify_artifacts)
