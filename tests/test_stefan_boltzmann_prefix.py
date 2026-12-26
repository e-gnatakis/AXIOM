"""Actual local replay and frozen-metadata negative controls."""
from copy import deepcopy
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
D = ROOT/"research"/"stefan-boltzmann-prefix"
SPEC = importlib.util.spec_from_file_location("stefan_replay", D/"replay.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
SOURCE_PIN = "e60de5e06435c58a71d1081cb77985754eeac908caf47b6722b5f0db1bfd2ee0"
REPORT_PIN = "cd19771b0b80c5f31d3ae88a9b705839ad13053861094aedf36ea789631bf2cd"


class StefanBoltzmannPrefixTests(unittest.TestCase):
    def test_exact_native_and_scoped_physical_replay(self):
        raw = (D/"source-metadata.json").read_bytes()
        expected = (D/"report.json").read_bytes()
        self.assertEqual(sha256(raw).hexdigest(), SOURCE_PIN)
        self.assertEqual(sha256(expected).hexdigest(), REPORT_PIN)
        run = subprocess.run([sys.executable, "-B", str(D/"replay.py"),
                             "--source-metadata", str(D/"source-metadata.json"),
                             "--source-metadata-sha256", SOURCE_PIN],
                             capture_output=True, timeout=30)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stdout, expected)
        report = json.loads(run.stdout)
        self.assertEqual([x["native_status"] for x in report["native_cases"]],
                         ["ACCEPTED", "ACCEPTED", "REJECTED", "REJECTED", "REJECTED"])
        self.assertTrue(all(x["repinned_tamper_refused"] and x["scope_flags_false"]
                            for x in report["native_cases"]))
        self.assertEqual([x["status"] for x in report["physical_mapping_decisions_conditional"]],
                         ["ACCEPTED", "REJECTED", "INCONCLUSIVE"])
        self.assertIsNone(report["source_binary_sha256"])
        for flag in ("source_identity_authenticated", "source_binary_rechecked",
                     "analytic_and_source_mapping_native_verified", "scientific_truth_established",
                     "physical_law_derived", "producer_authenticated", "canonical_promotion_authorized"):
            self.assertFalse(report[flag], flag)

    def test_repinned_source_constant_missing_premise_and_digest_refused_before_native(self):
        raw = (D/"source-metadata.json").read_bytes()
        original = json.loads(raw)
        changes = (
            lambda m: m["sources"][0].update(url="https://example.invalid/"),
            lambda m: m["constants"]["h"].update(num=662607016),
            lambda m: m["analytic_premises"].pop(),
            lambda m: m["sources"][0].update(source_binary_sha256="0"*64),
        )
        with patch.object(MODULE, "native_check", side_effect=AssertionError("native backend reached")):
            for change in changes:
                altered = deepcopy(original)
                change(altered)
                data = json.dumps(altered, indent=2, sort_keys=True, ensure_ascii=False).encode()+b"\n"
                with self.assertRaisesRegex(ValueError, "independently frozen version"):
                    MODULE.replay(data, sha256(data).hexdigest())
            with self.assertRaisesRegex(ValueError, "independently frozen version"):
                MODULE.replay(raw, "0"*64)

    def test_wrong_caller_pin_cli_has_no_success_output(self):
        run = subprocess.run([sys.executable, "-B", str(D/"replay.py"),
                             "--source-metadata", str(D/"source-metadata.json"),
                             "--source-metadata-sha256", "0"*64],
                             capture_output=True, timeout=30)
        self.assertEqual(run.returncode, 2)
        self.assertEqual(run.stdout, b"")
        self.assertIn(b"independently frozen version", run.stderr)
        self.assertNotIn(b"Traceback", run.stderr)
