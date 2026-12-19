import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from axiom.validator import PackageError, validate_file, validate_package


def sample():
    return {
        "format": "axiom.package/0.1",
        "claim": {"id": "sample-claim", "statement": "A selected coefficient is zero over F2.",
                  "scope": "One selected coefficient only."},
        "assumptions": ["The pinned fixture is the intended input."],
        "limitations": ["This is not a full decomposition proof."],
        "evidence": [
            {"id": "proof", "kind": "formal_proof", "backend": "AnTT", "description": "Backend proof check."},
            {"id": "audit", "kind": "test", "outcome": "passed", "description": "Fixture bridge audit."}
        ],
        "results": {"status": "PARTIALLY_VERIFIED", "evidence_refs": ["proof", "audit"]},
        "artifacts": []
    }


class ValidatorTests(unittest.TestCase):
    def test_valid_package(self):
        self.assertTrue(validate_package(sample())["valid"])

    def test_unknown_evidence_reference_rejected(self):
        data = sample()
        data["results"]["evidence_refs"].append("missing")
        with self.assertRaisesRegex(PackageError, "unknown evidence"):
            validate_package(data)

    def test_proved_requires_formal_proof(self):
        data = sample()
        data["results"] = {"status": "PROVED", "evidence_refs": ["audit"]}
        with self.assertRaisesRegex(PackageError, "formal_proof"):
            validate_package(data)

    def test_tested_requires_passed_test(self):
        data = sample()
        data["evidence"][1]["outcome"] = "failed"
        data["results"] = {"status": "TESTED", "evidence_refs": ["audit"]}
        with self.assertRaisesRegex(PackageError, "passed"):
            validate_package(data)

    def test_tested_rejects_mixed_pass_and_failure_evidence(self):
        data = sample()
        data["evidence"].append({"id": "second-test", "kind": "test", "outcome": "failed",
                                 "description": "A second test that failed."})
        data["results"] = {"status": "TESTED", "evidence_refs": ["audit", "second-test"]}
        with self.assertRaisesRegex(PackageError, "all referenced test evidence"):
            validate_package(data)

    def test_reproduced_rejects_mixed_reproduction_outcomes(self):
        data = sample()
        data["evidence"].extend([
            {"id": "rep-pass", "kind": "reproduction", "outcome": "passed",
             "description": "First reproduction passed."},
            {"id": "rep-fail", "kind": "reproduction", "outcome": "failed",
             "description": "Second reproduction failed."}
        ])
        data["results"] = {"status": "REPRODUCED", "evidence_refs": ["rep-pass", "rep-fail"]}
        with self.assertRaisesRegex(PackageError, "all referenced reproduction evidence"):
            validate_package(data)

    def test_duplicate_evidence_ids_rejected(self):
        data = sample()
        data["evidence"][1]["id"] = "proof"
        with self.assertRaisesRegex(PackageError, "duplicate"):
            validate_package(data)

    def test_artifact_hash_verified(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            payload = b"fixture\n"
            (root / "fixture.txt").write_bytes(payload)
            data = sample()
            data["artifacts"] = [{"path": "fixture.txt", "sha256": hashlib.sha256(payload).hexdigest()}]
            package = root / "package.json"
            package.write_text(json.dumps(data), encoding="utf-8")
            self.assertTrue(validate_file(package)["artifact_checks"][0]["verified"])

    def test_artifact_hash_mismatch_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "fixture.txt").write_text("wrong", encoding="utf-8")
            data = sample()
            data["artifacts"] = [{"path": "fixture.txt", "sha256": "0" * 64}]
            package = root / "package.json"
            package.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(PackageError, "mismatch"):
                validate_file(package)

    def test_path_traversal_rejected(self):
        data = sample()
        data["artifacts"] = [{"path": "../secret", "sha256": "0" * 64}]
        with self.assertRaisesRegex(PackageError, "inside"):
            validate_package(data)

    def test_unknown_status_rejected(self):
        data = sample()
        data["results"]["status"] = "TRUSTED"
        with self.assertRaisesRegex(PackageError, "results.status"):
            validate_package(data)


if __name__ == "__main__":
    unittest.main()
