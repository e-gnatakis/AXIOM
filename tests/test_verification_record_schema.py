import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

SCHEMA_PATH = (
    Path(__file__).parents[1]
    / "src"
    / "axiom"
    / "schemas"
    / "verification-record-0.1.schema.json"
)


class CommonVerificationRecordSchemaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(cls.schema)
        cls.validator = Draft202012Validator(cls.schema)

    def valid_record(self):
        digest = "a" * 64
        return {
            "format": "AXIOM-VERIFICATION-RECORD/0.1",
            "record_id": "cvr:lean:fixture-001",
            "created_at": "2026-12-19T12:00:00Z",
            "claim": {
                "reference": {"kind": "library_entity", "value": "claim-example"},
                "statement_digest": digest,
                "statement_media_type": "text/plain",
            },
            "verification": {
                "method": "formal_proof",
                "backend": {
                    "name": "Lean Lake comparator",
                    "version": "leanprover/lean4:v4.37.0",
                },
                "status": "ACCEPTED",
                "started_at": "2026-12-19T11:59:00Z",
                "completed_at": "2026-12-19T12:00:00Z",
                "execution": {
                    "timeout_seconds": 3600,
                    "elapsed_seconds": 42.5,
                    "exit_code": 0,
                    "sandbox": "Lake comparator bubblewrap sandbox",
                },
                "subject": [{
                    "role": "challenge",
                    "path": "Challenge.lean",
                    "sha256": digest,
                }],
                "configuration": [{
                    "path": "lake-manifest.json",
                    "sha256": digest,
                }],
            },
            "provenance": {
                "producer": "AXIOM",
                "producer_version": "0.1.0",
                "source_repository": "https://github.com/e-gnatakis/AXIOM",
                "source_commit": "a" * 40,
            },
            "trust_assumptions": ["The challenge statement and its imports are trusted."],
            "limitations": [
                "Backend acceptance is not a claim-level or scientific truth judgement."
            ],
        }

    def test_valid_record(self):
        self.assertEqual(list(self.validator.iter_errors(self.valid_record())), [])

    def test_backend_acceptance_is_not_claim_outcome_field(self):
        record = self.valid_record()
        record["claim_outcome"] = "PROVED"
        self.assertTrue(list(self.validator.iter_errors(record)))

    def test_rejects_unknown_status(self):
        record = self.valid_record()
        record["verification"]["status"] = "PROVED"
        self.assertTrue(list(self.validator.iter_errors(record)))

    def test_requires_sha256_for_subject(self):
        record = self.valid_record()
        del record["verification"]["subject"][0]["sha256"]
        self.assertTrue(list(self.validator.iter_errors(record)))

    def test_rejects_unknown_fields(self):
        record = self.valid_record()
        record["unreviewed_extension"] = True
        self.assertTrue(list(self.validator.iter_errors(record)))


if __name__ == "__main__":
    unittest.main()
