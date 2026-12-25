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
