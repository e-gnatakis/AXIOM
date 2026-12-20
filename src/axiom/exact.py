"""Exact, keyed comparison of preserved outputs. No submitted code is executed."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re

from jsonschema import Draft202012Validator

from axiom import __version__

SCHEMA = Path(__file__).with_name("schemas") / "verification-record-0.1.schema.json"


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(raw):
    return sha256(raw).hexdigest()


def index(rows):
    """Check for duplicate names before converting a sequence to a mapping."""
    values = {}
    for key, value in rows:
        if not isinstance(key, str) or not key.strip() or key in values:
            raise ValueError("expected unique nonempty observation keys")
        if type(value) is not bytes or not value:
            raise ValueError("expected nonempty observation bytes")
        values[key] = value
    return values


def compare(reference, candidate, *, expected_count):
    """Malformed or misaligned samples produce no verdict."""
    if type(expected_count) is not int or expected_count <= 0:
        raise ValueError("expected a positive observation count")
    left, right = index(reference), index(candidate)
    if len(left) != expected_count or left.keys() != right.keys():
        raise ValueError("observation counts or keys differ from the comparison design")
    different = [key for key in sorted(left) if left[key] != right[key]]
    return {
        "format": "AXIOM-EXACT-PAIRS/0.1",
        "expected_count": expected_count,
        "matched": expected_count - len(different),
        "mismatched": len(different),
        "first_difference": different[0] if different else None,
        "projection_sha256": {
            name: digest(encoded({key: value.hex() for key, value in rows.items()}))
            for name, rows in (("reference", left), ("candidate", right))
        },
        "status": "REJECTED" if different else "ACCEPTED",
    }


def run(reference, candidate, *, expected_count, statement, claim_id, projection,
        reference_bytes, candidate_bytes, claim_kind="axiom_claim", source_commit=None):
    """Return a CVR and the exact report bytes for caller-supplied projections."""
    if not all(type(raw) is bytes and raw.strip() for raw in
               (statement, projection, reference_bytes, candidate_bytes)):
        raise ValueError("expected nonempty source, statement and projection bytes")
    if not statement.decode("utf-8").strip() or not isinstance(claim_id, str) or not claim_id.strip():
        raise ValueError("expected a statement and claim ID")
    provenance = {"producer": "AXIOM", "producer_version": __version__}
    if source_commit is not None:
        if not re.fullmatch("[a-f0-9]{40}", source_commit):
            raise ValueError("expected full AXIOM commit SHA")
        provenance.update(source_repository="https://github.com/e-gnatakis/AXIOM", source_commit=source_commit)
    started = datetime.now(timezone.utc).isoformat()
    result = compare(reference, candidate, expected_count=expected_count)
    completed = datetime.now(timezone.utc).isoformat()
    report = encoded(result)
    record = {
        "format": "AXIOM-VERIFICATION-RECORD/0.1",
        "created_at": completed,
        "claim": {"reference": {"kind": claim_kind, "value": claim_id},
                  "statement_digest": digest(statement), "statement_media_type": "text/plain"},
        "verification": {
            "method": "reproduction",
            "backend": {"name": "AXIOM exact pairs", "version": "0.1"},
            "status": result["status"], "started_at": started, "completed_at": completed,
            "subject": [{"role": role, "path": role + ".bin", "sha256": digest(raw)}
                        for role, raw in (("reference", reference_bytes), ("candidate", candidate_bytes))],
            "configuration": [{"path": "projection", "sha256": digest(projection)}],
            "report": {"media_type": "application/json", "sha256": digest(report)},
        },
        "provenance": provenance,
        "trust_assumptions": [
            "Review the projection, sampling design and mapping from each source to its keyed bytes.",
            "Source identity, provenance and independence require separate assessment."],
        "limitations": [
            "Compares preserved outputs only. No raw-data pipeline or proof kernel is run.",
            "A mismatch rejects exact agreement for this sample. Its cause is undetermined."],
    }
    record["record_id"] = "cvr:exact:" + digest(encoded(record))
    Draft202012Validator(json.loads(SCHEMA.read_bytes())).validate(record)
    return record, report
