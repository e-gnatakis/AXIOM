import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from jsonschema import Draft202012Validator

from axiom.exact import digest
from axiom.validate import validate_bundle

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / 'src/axiom/schemas/local-check-0.1.schema.json').read_bytes())


def cli(*args):
    return subprocess.run([sys.executable, "-m", "axiom.local_check", *map(str, args)],
                          capture_output=True, text=True)


class RouterTests(unittest.TestCase):
    def test_bundle_envelope_and_original_contract(self):
        bundle = ROOT / "examples/minimal"
        result = cli("validate-bundle", bundle)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        Draft202012Validator(SCHEMA).validate(report)
        self.assertEqual(report["format"], "AXIOM-LOCAL-CHECK/0.1")
        self.assertEqual(report["status"], "VALIDATED")
        self.assertIsNone(report["claim_outcome"])
        self.assertFalse(report["truth_established"])
        self.assertFalse(report["canonical_promotion_authorized"])
        self.assertEqual(report["result"]["manifest_sha256"],
                         digest((bundle / "bundle.json").read_bytes()))
        self.assertNotIn("manifest_sha256", validate_bundle(bundle))

    def test_bundle_uses_the_same_schema_bytes_it_pins(self):
        from unittest.mock import patch
        from axiom import local_check, validate
        from axiom.exact import encoded
        real = ROOT / "examples/minimal"
        schema = validate.SCHEMA_PATH
        original_schema = schema.read_bytes()
        original_manifest = (real / "bundle.json").read_bytes()
        good_pins = {"bundle_manifest": digest(original_manifest), "schema": digest(original_schema)}
        good = local_check.validate_result_envelope(local_check.check_bundle(real, good_pins))
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            invalid = json.loads(original_manifest)
            invalid.update(claims=[], evidence=[], verifications=[])
            raw = encoded(invalid) + b"\n"
            (folder / "bundle.json").write_bytes(raw)
            pins = {"bundle_manifest": digest(raw), "schema": good_pins["schema"]}
            with self.assertRaises(validate.BundleValidationError):
                local_check.check_bundle(folder, pins)
            normal_read = Path.read_bytes
            observed = []

            def schema_interleaving(path):
                if path == schema:
                    observed.append(path)
                    return b"{}" if len(observed) == 2 else original_schema
                return normal_read(path)

            with patch.object(Path, "read_bytes", schema_interleaving):
                self.assertEqual(digest(schema.read_bytes()), pins["schema"])
                with self.assertRaisesRegex(validate.BundleValidationError,
                                            "schema differs from independently pinned digest"):
                    local_check.validate_result_envelope(local_check.check_bundle(folder, pins))
                self.assertEqual(len(observed), 2)
            again = local_check.validate_result_envelope(local_check.check_bundle(real, good_pins))
            self.assertEqual(encoded(good), encoded(again))
            self.assertNotIn("builtin_schema_sha256", again["result"])
            self.assertNotIn("builtin_schema_sha256", validate.validate_bundle(real))

    def test_unsupported_method_and_tampered_bundle_fail_closed(self):
        unsupported = cli("execute-code", "arbitrary")
        self.assertEqual(unsupported.returncode, 2)
        self.assertEqual(unsupported.stdout, "")
        with tempfile.TemporaryDirectory() as work:
            folder = shutil.copytree(ROOT / "examples/minimal", Path(work) / "bundle")
            raw = json.loads((folder / "bundle.json").read_bytes())
            path = folder / raw["evidence"][0]["path"]
            path.write_bytes(path.read_bytes() + b"tampered")
            result = cli("validate-bundle", folder)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")

    def test_bound_rejected_exact_replay_is_consistent_not_proved(self):
        fixture = ROOT / "examples/exact-pairs"
        with tempfile.TemporaryDirectory() as work:
            out = Path(work) / "replay"
            common = [str(fixture/"reference.json"), str(fixture/"candidate.json"),
                      "--statement", str(fixture/"statement.txt"), "--claim-id", "exact-fixture",
                      "--expected-count", "2", "--expected-keys", str(fixture/"expected-keys.json")]
            run = subprocess.run([sys.executable, "-m", "axiom.exact_cli", "run",
                                  *common, "--output-dir", str(out)], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            before = {p.name: p.read_bytes() for p in out.iterdir()}
            replay = ["--record", out/"record.json", "--report", out/"report.json"]
            checked = cli("replay-exact", *common, *replay, "--expect-status", "REJECTED")
            self.assertEqual(checked.returncode, 0, checked.stderr)
            result = json.loads(checked.stdout)
            Draft202012Validator(SCHEMA).validate(result)
            self.assertEqual(result["status"], "CONSISTENT")
            self.assertEqual(result["result"]["recorded_status"], "REJECTED")
            self.assertTrue(result["result"]["expected_keyset_checked"])
            self.assertEqual(len(result["provenance"]["inputs"]), 6)
            self.assertIsNone(result["claim_outcome"])
            self.assertEqual(before, {p.name: p.read_bytes() for p in out.iterdir()})
            failed = cli("replay-exact", *common, *replay, "--expect-status", "ACCEPTED")
            self.assertEqual(failed.returncode, 2)
            self.assertEqual(failed.stdout, "")

    def test_manifest_symlink_and_reversed_precise_times(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            folder = shutil.copytree(ROOT / "examples/minimal", root / "bundle")
            path = folder / "bundle.json"
            original = path.read_bytes()
            data = json.loads(original)
            data["verifications"][0]["started_at"] = "2026-01-01T00:00:00.0000009Z"
            data["verifications"][0]["completed_at"] = "2026-01-01T00:00:00.0000001Z"
            path.write_text(json.dumps(data))
            result = cli("validate-bundle", folder)
            self.assertEqual(result.returncode, 2)
            self.assertIn("completes before it starts", result.stderr)
            path.unlink()
            target = root / "manifest.json"
            target.write_bytes(original)
            path.symlink_to(target)
            result = cli("validate-bundle", folder)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")

    def test_strict_envelope_and_cross_field_digest_guard(self):
        import copy
        from jsonschema import ValidationError
        from axiom.local_check import validate_result_envelope

        result = json.loads(cli("validate-bundle", ROOT/"examples/minimal").stdout)
        validate_result_envelope(result)
        forged = copy.deepcopy(result)
        forged["result"]["canonical_promotion_authorized"] = True
        with self.assertRaises(ValidationError):
            validate_result_envelope(forged)
        forged = copy.deepcopy(result)
        forged["result"]["manifest_sha256"] = "0"*64
        # The standard schema cannot express cross-field equality.
        Draft202012Validator(SCHEMA).validate(forged)
        with self.assertRaisesRegex(ValueError, "manifest digest differs"):
            validate_result_envelope(forged)
        forged = copy.deepcopy(result)
        forged["result"]["evidence_files"] = 9
        with self.assertRaisesRegex(ValueError, "evidence count differs"):
            validate_result_envelope(forged)
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)/"exact"
            fixture = ROOT/"examples/exact-pairs"
            common = [str(fixture/"reference.json"), str(fixture/"candidate.json"),
                      "--statement", str(fixture/"statement.txt"), "--claim-id", "exact-fixture",
                      "--expected-count", "2", "--expected-keys", str(fixture/"expected-keys.json")]
            run = subprocess.run([sys.executable, "-m", "axiom.exact_cli", "run",
                                  *common, "--output-dir", str(folder)], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            actual = cli("replay-exact", *common, "--record", folder/"record.json",
                         "--report", folder/"report.json")
            self.assertEqual(actual.returncode, 0, actual.stderr)
            replay = json.loads(actual.stdout)
            validate_result_envelope(replay)
            forged = copy.deepcopy(replay)
            forged["result"]["claim_outcome"] = "PROVED"
            with self.assertRaises(ValidationError):
                validate_result_envelope(forged)
            forged = copy.deepcopy(replay)
            forged["result"]["expected_keys_sha256"] = "0"*64
            with self.assertRaisesRegex(ValueError, "expected key manifest digest differs"):
                validate_result_envelope(forged)

    def test_deeply_nested_manifest_is_clean_cli_failure(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            (folder/"bundle.json").write_text("["*10000+"0"+"]"*10000)
            result = cli("validate-bundle", folder)
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertEqual(result.stdout, "")
            self.assertNotIn("Traceback", result.stderr)
