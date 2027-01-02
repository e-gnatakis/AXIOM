"""Run from a trusted venv. Read-only with respect to the three projects."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

EXAMPLE = Path(__file__).resolve().parent
CLAIM = "noaa-marine-co2-decade-contrast"
REPORT_SHA = "b36fdbd1260b8dc4252b1065693771e34aa6c92d46d9a75dd5d1d078537f7b4c"
DOSSIER_SHA = "f991af4ebf227c66b66f7a46a6fc5ad06ba815a8adf6c7ca3080bf08775f73ae"


def run(*args, isolated=True):
    flags = ["-I"] if isolated else ["-E", "-s"]
    return subprocess.run([sys.executable, *flags, "-B", *args],
                          capture_output=True, timeout=60)


class InstalledChecks(unittest.TestCase):
    def checked(self, result):
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace")[:800])
        return result.stdout

    def test_pinned_result(self):
        raw = self.checked(run(EXAMPLE / "replay.py", "--installed", self.library))
        self.assertEqual(hashlib.sha256(raw).hexdigest(), REPORT_SHA)

    def test_separate_runtime_record(self):
        result = run(EXAMPLE / "replay.py", "--installed", self.library, "--environment")
        raw = self.checked(result)
        env = json.loads(result.stderr)
        self.assertEqual(env["mode"], "installed")
        self.assertTrue(env["isolated"])
        self.assertEqual(env["report_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(env["report_sha256"], REPORT_SHA)
        self.assertEqual(set(env["packages"]), {"axiom", "koinon_commons"})

    def test_explicit_opt_in(self):
        result = run(EXAMPLE / "replay.py", self.library)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"explicitly select --installed", result.stderr)
        self.assertFalse(result.stdout)

    def test_requires_isolation(self):
        result = run(EXAMPLE / "replay.py", "--installed", self.library, isolated=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"and python -I", result.stderr)
        self.assertFalse(result.stdout)

    def test_graph_binding(self):
        # The Library exporter imports reviewed siblings from its scripts folder.
        export = self.library / "scripts/export_claim_evidence.py"
        raw = self.checked(run(export, "export", CLAIM, isolated=False))
        self.assertEqual(hashlib.sha256(raw).hexdigest(), DOSSIER_SHA)
        dossier = json.loads(raw)
        result = json.loads(self.checked(run(EXAMPLE / "replay.py", "--installed", self.library)))
        claim = "claim-" + CLAIM
        artifact = "artifact-noaa-global-co2-report"
        self.assertEqual(dossier["claim_entity"]["id"], claim)
        self.assertEqual({(e["subject"], e["predicate"], e["object"]) for e in dossier["direct_relations"]},
                         {(claim, "depends_on", "artifact-noaa-global-co2-pinned"),
                          (artifact, "supports", claim)})
        reports = [e["sha256"] for e in dossier["connected_entities"] if e["id"] == artifact]
        self.assertEqual(reports, [result["library_output_sha256"]])
        self.assertEqual(dossier["canonical_records_for_claim"], [])
        self.assertIs(dossier["canonical_promotion_authorized"], False)
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "dossier.json"
            path.write_bytes(raw)
            verified = json.loads(self.checked(run(export, "verify", CLAIM, path, isolated=False)))
            self.assertEqual(verified["status"], "MATCHES_LOCAL_SNAPSHOT")
            self.assertIs(verified["truth_established"], False)
            self.assertIs(verified["artifacts_verified"], True)
            self.assertIs(verified["calculation_reproduced"], False)
            self.assertIs(verified["independent_replication_performed"], False)
            dossier["canonical_promotion_authorized"] = True
            path.write_text(json.dumps(dossier), encoding="utf-8")
            refused = run(export, "verify", CLAIM, path, isolated=False)
            self.assertNotEqual(refused.returncode, 0)
            self.assertIn(b"bundle differs from current local snapshot", refused.stderr)
            self.assertFalse(refused.stdout)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library", type=Path)
    InstalledChecks.library = parser.parse_args().library.resolve(strict=True)
    unittest.main(argv=["installed_checks.py"], verbosity=2)
