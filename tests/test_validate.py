import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from axiom.validate import BundleValidationError, validate_bundle


class ValidateBundleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        evidence_dir = self.root / "evidence"
        evidence_dir.mkdir()
        artifact = evidence_dir / "result.txt"
        artifact.write_text("independent evidence\n", encoding="utf-8")
        digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
        self.bundle = {
            "format": "AXIOM-CLAIM-BUNDLE/0.1",
            "bundle_id": "example-001",
            "created_at": "2026-12-19T10:00:00Z",
            "claims": [{
                "claim_id": "claim-1",
                "statement": "The example artifact contains the declared result.",
                "scope": "The bytes in evidence/result.txt only.",
                "assumptions": ["The file was obtained from the stated source."],
                "evidence_refs": ["evidence-1"],
            }],
            "evidence": [{
                "evidence_id": "evidence-1",
                "path": "evidence/result.txt",
                "sha256": digest,
                "media_type": "text/plain",
                "description": "Small fixture used by the validator tests.",
            }],
            "verifications": [{
                "verification_id": "verification-1",
                "claim_ref": "claim-1",
                "method": "inspection",
                "outcome": "INCONCLUSIVE",
                "backend": "AXIOM package-integrity validator",
                "backend_version": "0.1.0",
                "scope": "Schema, references, path safety, and artifact hash only.",
                "assumptions": [],
                "evidence_refs": ["evidence-1"],
                "started_at": "2026-12-19T10:00:00Z",
                "completed_at": "2026-12-19T10:00:01Z",
            }],
        }
        self.write_manifest()

    def tearDown(self):
        self.temp.cleanup()

    def write_manifest(self):
        (self.root / "bundle.json").write_text(
            json.dumps(self.bundle, indent=2) + "\n", encoding="utf-8"
        )

    def test_valid_bundle_checks_hashes_and_does_not_claim_truth(self):
        report = validate_bundle(self.root)
        self.assertTrue(report["valid"])
        self.assertEqual(report["claims"], 1)
        self.assertEqual(report["evidence_files"], 1)
        self.assertFalse(report["truth_established"])
        self.assertFalse(report["proofs_executed"])

    def test_bad_timestamps_fail_with_a_validation_error(self):
        for field in ("created_at", "started_at", "completed_at"):
            item = self.bundle if field == "created_at" else self.bundle["verifications"][0]
            original = item[field]
            for bad in ("not a date", "2026-02-30T00:00:00Z", "2026-12-19T10:00:00",
                        "2026-12-19T10:00:00+00:60"):
                item[field] = bad
                self.write_manifest()
                with self.subTest(field=field, bad=bad), self.assertRaises(BundleValidationError):
                    validate_bundle(self.root)
            item[field] = original

    def test_offsets_are_compared_as_instants(self):
        self.bundle["verifications"][0]["started_at"] = "2026-12-19T12:00:00+02:00"
        self.write_manifest()
        self.assertTrue(validate_bundle(self.root)["valid"])

    def test_tampered_evidence_is_rejected(self):
        (self.root / "evidence/result.txt").write_text("tampered\n", encoding="utf-8")
        with self.assertRaisesRegex(BundleValidationError, "SHA-256 mismatch"):
            validate_bundle(self.root)

    def test_unknown_claim_reference_is_rejected(self):
        self.bundle["verifications"][0]["claim_ref"] = "missing-claim"
        self.write_manifest()
        with self.assertRaisesRegex(BundleValidationError, "unknown claim"):
            validate_bundle(self.root)

    def test_unknown_evidence_reference_is_rejected(self):
        self.bundle["claims"][0]["evidence_refs"] = ["missing-evidence"]
        self.write_manifest()
        with self.assertRaisesRegex(BundleValidationError, "unknown evidence"):
            validate_bundle(self.root)

    def test_duplicate_claim_ids_are_rejected(self):
        self.bundle["claims"].append(dict(self.bundle["claims"][0]))
        self.write_manifest()
        with self.assertRaisesRegex(BundleValidationError, "duplicate claim"):
            validate_bundle(self.root)

    def refutation(self):
        check = self.bundle["verifications"][0]
        check.update(method="test", outcome="DISPROVED",
                     scope=self.bundle["claims"][0]["scope"],
                     assumptions=self.bundle["claims"][0]["assumptions"],
                     refutation={"kind": "counterexample", "evidence_ref": "evidence-1",
                                 "explanation": "The artifact contains different text."})
        return check

    def test_inspection_or_failed_proof_cannot_declare_disproof(self):
        check = self.bundle["verifications"][0]
        for method in ("inspection", "test", "formal_proof", "other", "reproduction"):
            check.update(method=method, outcome="DISPROVED")
            self.write_manifest()
            with self.subTest(method=method), self.assertRaises(BundleValidationError):
                validate_bundle(self.root)

    def test_refutation_requires_a_witness_or_proof_of_negation(self):
        check = self.refutation()
        self.write_manifest()
        self.assertFalse(validate_bundle(self.root)["truth_established"])
        check["refutation"]["kind"] = "proof_of_negation"
        self.write_manifest()
        with self.assertRaises(BundleValidationError):
            validate_bundle(self.root)
        check["method"] = "formal_proof"
        self.write_manifest()
        self.assertTrue(validate_bundle(self.root)["valid"])

    def test_refutation_rejects_drift_and_misplaced_evidence(self):
        for key, value in (("scope", "other"), ("assumptions", []),
                           ("method", "inspection"), ("outcome", "TESTED")):
            check = self.refutation()
            check[key] = value
            self.write_manifest()
            with self.subTest(field=key), self.assertRaises(BundleValidationError):
                validate_bundle(self.root)
        check = self.refutation()
        check["refutation"]["evidence_ref"] = "unlinked"
        self.write_manifest()
        with self.assertRaisesRegex(BundleValidationError, "linked"):
            validate_bundle(self.root)
        self.refutation()
        self.bundle["claims"][0]["evidence_refs"] = []
        self.write_manifest()
        with self.assertRaisesRegex(BundleValidationError, "linked"):
            validate_bundle(self.root)

    def test_empty_evidence_cannot_refute(self):
        self.refutation()
        (self.root / "evidence/result.txt").write_bytes(b"")
        self.bundle["evidence"][0]["sha256"] = hashlib.sha256(b"").hexdigest()
        self.write_manifest()
        with self.assertRaisesRegex(BundleValidationError, "empty refutation"):
            validate_bundle(self.root)

    def test_no_conclusive_outcome_without_evidence_even_with_custom_schema(self):
        schema = self.root / "custom.json"
        schema.write_text("{}")
        for method, outcome in (("test", "TESTED"), ("formal_proof", "PROVED"),
                                ("reproduction", "REPRODUCED"), ("inspection", "PARTIALLY_VERIFIED")):
            self.bundle["verifications"][0].update(method=method, outcome=outcome, evidence_refs=[])
            self.write_manifest()
            with self.subTest(outcome=outcome), self.assertRaises(BundleValidationError):
                validate_bundle(self.root, schema)

    def test_duplicate_json_outcome_rejected(self):
        p = self.root / "bundle.json"
        p.write_text(p.read_text().replace('"outcome":', '"outcome": "DISPROVED", "outcome":'))
        with self.assertRaisesRegex(BundleValidationError, "duplicate JSON"):
            validate_bundle(self.root)

    def test_proved_outcome_requires_formal_proof_method(self):
        self.bundle["verifications"][0]["outcome"] = "PROVED"
        self.bundle["verifications"][0]["method"] = "inspection"
        self.write_manifest()
        with self.assertRaisesRegex(BundleValidationError, "requires method formal_proof"):
            validate_bundle(self.root)

    def test_verification_cannot_end_before_it_starts(self):
        self.bundle["verifications"][0]["completed_at"] = "2026-12-19T09:59:59Z"
        self.write_manifest()
        with self.assertRaisesRegex(BundleValidationError, "completes before it starts"):
            validate_bundle(self.root)

    def test_parent_traversal_is_rejected(self):
        self.bundle["evidence"][0]["path"] = "../outside.txt"
        self.write_manifest()
        with self.assertRaisesRegex(BundleValidationError, "unsafe component"):
            validate_bundle(self.root)

    def test_absolute_path_is_rejected(self):
        self.bundle["evidence"][0]["path"] = str((self.root / "evidence/result.txt").resolve())
        self.write_manifest()
        with self.assertRaisesRegex(BundleValidationError, "must be relative"):
            validate_bundle(self.root)

    def test_schema_rejects_unknown_top_level_fields(self):
        self.bundle["surprise"] = "not in v0.1"
        self.write_manifest()
        with self.assertRaisesRegex(BundleValidationError, "schema validation failed"):
            validate_bundle(self.root)

    def test_duplicate_evidence_ids_are_rejected(self):
        self.bundle["evidence"].append(dict(self.bundle["evidence"][0]))
        self.write_manifest()
        with self.assertRaisesRegex(BundleValidationError, "duplicate evidence identifiers"):
            validate_bundle(self.root)

    def test_duplicate_verification_ids_are_rejected(self):
        self.bundle["verifications"].append(dict(self.bundle["verifications"][0]))
        self.write_manifest()
        with self.assertRaisesRegex(BundleValidationError, "duplicate verification identifiers"):
            validate_bundle(self.root)

    def test_symlink_evidence_is_rejected(self):
        link = self.root / "evidence" / "linked-result.txt"
        link.symlink_to(self.root / "evidence" / "result.txt")
        self.bundle["evidence"][0]["path"] = "evidence/linked-result.txt"
        self.write_manifest()
        with self.assertRaisesRegex(BundleValidationError, "symlink evidence paths are not allowed"):
            validate_bundle(self.root)

    def test_invalid_datetime_format_is_rejected(self):
        self.bundle["verifications"][0]["started_at"] = "2026-99-99T25:61:61Z"
        self.write_manifest()
        with self.assertRaisesRegex(BundleValidationError, "contains an invalid date-time"):
            validate_bundle(self.root)


if __name__ == "__main":
    unittest.main()
