"""Saved-envelope consumer regressions use actual CLI and independent pins."""
import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from axiom.exact import digest
from axiom.exact_cli import _read_local
from axiom.local_check import validate_result_envelope

ROOT = Path(__file__).resolve().parents[1]


def cli(*args):
    return subprocess.run([sys.executable, "-m", "axiom.local_check", *map(str, args)],
                          capture_output=True, text=True, timeout=15)


def pins(files):
    return [arg for role, path in files.items()
            for arg in ("--pin", role+"="+digest(path.read_bytes()))]


class SavedEnvelopeTests(unittest.TestCase):
    def assert_rejected(self, result):
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertNotIn("Traceback", result.stderr)

    def test_bundle_replay_and_refuse_consistent_forgery(self):
        with tempfile.TemporaryDirectory() as work:
            folder = shutil.copytree(ROOT/"examples/minimal", Path(work)/"bundle")
            saved = Path(work)/"saved.json"
            original = cli("validate-bundle", folder)
            self.assertEqual(original.returncode, 0, original.stderr)
            envelope = json.loads(original.stdout)
            saved.write_text(json.dumps(envelope, sort_keys=True))
            options = pins({"bundle_manifest": folder/"bundle.json",
                            "schema": ROOT/"src/axiom/schemas/claim-bundle-0.1.schema.json"})
            args = ["validate-bundle", folder, "--compare-envelope", saved,
                    "--expect-bundle-id", envelope["result"]["bundle_id"], *options]
            before = {p: p.read_bytes() for p in folder.rglob("*") if p.is_file()}
            check = cli(*args)
            self.assertEqual(check.returncode, 0, check.stderr)
            self.assertEqual(json.loads(check.stdout), envelope)
            self.assertEqual(before, {p: p.read_bytes() for p in before})
            # Schema and helper allow internally consistent false facts.
            false = copy.deepcopy(envelope)
            false["result"]["claims"] += 1
            validate_result_envelope(false)
            saved.write_text(json.dumps(false))
            self.assert_rejected(cli(*args))
            # Self-rehash both provenance and nested digest, still untrusted.
            false = copy.deepcopy(envelope)
            false["provenance"]["inputs"][0]["sha256"] = "0"*64
            false["result"]["manifest_sha256"] = "0"*64
            validate_result_envelope(false)
            saved.write_text(json.dumps(false))
            self.assert_rejected(cli(*args))
            saved.write_text(original.stdout)
            self.assert_rejected(cli(*args[:-2]))
            self.assert_rejected(cli(*args, *options[:2]))
            self.assert_rejected(cli(*args, "--expect-bundle-id", "wrong"))
            manifest = folder/"bundle.json"
            manifest.write_bytes(manifest.read_bytes()+b" ")
            self.assert_rejected(cli(*args))

    def test_duplicate_deep_and_nonregular_envelope_cleanly_rejected(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            folder = ROOT/"examples/minimal"
            result = cli("validate-bundle", folder)
            self.assertEqual(result.returncode, 0, result.stderr)
            env = json.loads(result.stdout)
            saved = root/"saved.json"
            args = ["validate-bundle", folder, "--compare-envelope", saved,
                    "--expect-bundle-id", env["result"]["bundle_id"],
                    *pins({"bundle_manifest": folder/"bundle.json",
                           "schema": ROOT/"src/axiom/schemas/claim-bundle-0.1.schema.json"})]
            for content in ('{"format":0,'+result.stdout.lstrip()[1:], "["*10000+"0"+"]"*10000,
                            "NaN", " "*((16<<20)+1)):
                saved.write_text(content)
                self.assert_rejected(cli(*args))
            saved.unlink()
            target = root/"target"
            target.write_text(result.stdout)
            saved.symlink_to(target)
            self.assert_rejected(cli(*args))
            saved.unlink()
            if hasattr(os, "mkfifo"):
                os.mkfifo(saved)
                self.assert_rejected(cli(*args))

    @unittest.skipUnless(hasattr(os, "mkfifo") and hasattr(os, "O_NONBLOCK"), "POSIX race test")
    def test_regular_to_fifo_substitution_is_not_blocking(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work)/"artifact"
            path.write_bytes(b"data")
            open_orig = os.open

            def swap(name, flags, *args, **kwargs):
                path.rename(path.with_suffix(".original"))
                os.mkfifo(path)
                return open_orig(name, flags, *args, **kwargs)

            with patch("axiom.safe_read.os.open", side_effect=swap):
                with self.assertRaises((ValueError, OSError)):
                    _read_local(path)

    def test_exact_replay_pinned_claim_and_status(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            fixture = ROOT/"examples/exact-pairs"
            out = root/"exact"
            common = [str(fixture/"reference.json"), str(fixture/"candidate.json"),
                      "--statement", str(fixture/"statement.txt"), "--claim-id", "exact-fixture",
                      "--expected-count", "2", "--expected-keys", str(fixture/"expected-keys.json")]
            run = subprocess.run([sys.executable, "-m", "axiom.exact_cli", "run",
                                  *common, "--output-dir", str(out)], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            replay = ["replay-exact", *common, "--record", out/"record.json",
                      "--report", out/"report.json", "--expect-status", "REJECTED"]
            actual = cli(*replay)
            self.assertEqual(actual.returncode, 0, actual.stderr)
            report = json.loads(actual.stdout)
            saved = root/"saved.json"
            saved.write_text(actual.stdout)
            independent = pins({"reference": fixture/"reference.json", "candidate": fixture/"candidate.json",
                                "statement": fixture/"statement.txt", "expected_keys": fixture/"expected-keys.json",
                                "record": out/"record.json", "report": out/"report.json"})
            args = [*replay, "--compare-envelope", saved, *independent]
            verified = cli(*args)
            self.assertEqual(verified.returncode, 0, verified.stderr)
            self.assertEqual(json.loads(verified.stdout), report)
            self.assertEqual(report["result"]["recorded_status"], "REJECTED")
            forged = copy.deepcopy(report)
            forged["result"]["recorded_status"] = "ACCEPTED"
            validate_result_envelope(forged)
            saved.write_text(json.dumps(forged))
            self.assert_rejected(cli(*args))
            saved.write_text(actual.stdout)
            self.assert_rejected(cli(*args, "--claim-id", "another"))
            self.assert_rejected(cli(*args, "--expect-status", "ACCEPTED"))
            (out/"report.json").write_bytes((out/"report.json").read_bytes()+b" ")
            self.assert_rejected(cli(*args))
