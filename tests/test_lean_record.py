import hashlib
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from lean_reports import report_for
from axiom.backends.lean import inspect_lean_project, verify_lean_project
from axiom.lean_record import export_record
from axiom.lean_recheck import recheck


class LeanRecordTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "fixture"
        shutil.copytree(Path(__file__).parents[1] / "examples/lean-comparator", self.root,
                        ignore=shutil.ignore_patterns(".lake"))

    def run_adapter(self, judgement="accepted", code=0, config="comparator.json", **pins):
        def launch(*args, stdout, **kwargs):
            settings = json.loads((self.root / config).read_bytes())
            data = report_for(settings, "check_axioms" if judgement == "failure" else None)
            data["judgement"] = judgement
            stdout.write(json.dumps(data).encode())
            return type("Process", (), {"wait": lambda self, timeout: code})()

        with patch("axiom.backends.lean.platform.system", return_value="Linux"), \
                patch("axiom.backends.lean.os.geteuid", return_value=1000, create=True), \
                patch("axiom.backends.lean.shutil.which", return_value="/mock/lake"), \
                patch("axiom.backends.lean.subprocess.Popen", side_effect=launch):
            return verify_lean_project(self.root, config_file=config, **pins)

    def evidence(self, run):
        report = json.dumps(run).encode()
        record = export_record(report, self.root, "fixture", source_commit="a" * 40)
        config = run["comparator_config"]
        bindings = {"fixture": {"statement_digest": config["challenge_source_sha256"],
                                "config_sha256": [config["sha256"]]}}
        return dict(record_bytes=json.dumps(record).encode(), report_bytes=report,
                    project=self.root, bindings_bytes=json.dumps(bindings).encode(),
                    claim_id="fixture", source_commit="a" * 40,
                    report_sha256=hashlib.sha256(report).hexdigest())

    def test_offline_recheck_preserves_all_outcomes_without_launching_lean(self):
        for verdict, code, status in (("accepted", 0, "ACCEPTED"), ("failure", 1, "REJECTED"),
                                      ("could_not_run", 2, "INCONCLUSIVE")):
            evidence = self.evidence(self.run_adapter(verdict, code))
            with self.subTest(status=status), patch("subprocess.Popen", side_effect=AssertionError):
                result = recheck(**evidence)
                self.assertEqual(result["recorded_status"], status)
                self.assertTrue(result["consistent"] and result["external_report_digest_checked"])
                for key in ("proofs_executed", "truth_established", "producer_authenticated"):
                    self.assertFalse(result[key])

    def test_pinned_report_still_exports_and_rechecks_without_authentication(self):
        inspection = inspect_lean_project(self.root)
        run = self.run_adapter(expected_project_manifest_sha256=inspection["project_source_manifest_sha256"],
                               expected_config_sha256=inspection["comparator_config"]["sha256"])
        with patch("subprocess.Popen", side_effect=AssertionError):
            evidence = self.evidence(run)
            self.assertFalse(recheck(**evidence)["producer_authenticated"])
        for change in ({"expected_config_sha256": "0" * 64}, {"matched_before_execution": 1},
                       {"expected_project_manifest_sha256": "0" * 64}, {"extra": "unsupported"}):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "input pin metadata"):
                broken = dict(run, input_pins=dict(run["input_pins"], **change))
                export_record(json.dumps(broken).encode(), self.root, "fixture")

    def test_path_lock_archive_remains_legacy_only_even_with_raw_report_pin(self):
        (self.root / "lake-manifest.json").write_text(json.dumps({
            "version": "1.3.0", "packages": [{
                "type": "path", "scope": "", "name": "dep",
                "manifestFile": "lake-manifest.json", "inherited": False,
                "dir": "../dep", "copy": False, "configFile": "lakefile.toml"
            }]
        }))
        run = self.run_adapter()
        good = self.evidence(run)
        pair = dict(expected_project_manifest_sha256=run["project_source_manifest_sha256"],
                    expected_config_sha256=run["comparator_config"]["sha256"])
        with patch("subprocess.Popen", side_effect=AssertionError) as launch:
            legacy = recheck(**good)
            self.assertTrue(legacy["external_report_digest_checked"])
            self.assertNotIn("external_input_pins_checked", legacy)
            self.assertTrue(legacy["consistent"])
            with self.assertRaisesRegex(ValueError, "path dependencies"):
                recheck(**good, **pair)
            with self.assertRaisesRegex(ValueError, "path dependencies"):
                recheck(**dict(good, report_sha256=None), **pair)
            with self.assertRaisesRegex(ValueError, "external digest"):
                recheck(**dict(good, report_sha256="0" * 64), **pair)
            launch.assert_not_called()

    def test_exact_reconstructed_challenge_is_optional_and_additive(self):
        run = self.run_adapter()
        good = self.evidence(run)
        source = (self.root / run["comparator_config"]["challenge_source_path"]).read_bytes()
        original = recheck(**good)
        self.assertNotIn("reconstructed_challenge_checked", original)
        self.assertEqual(recheck(**good, reconstructed_challenge=source),
                         dict(original, reconstructed_challenge_checked=True))
        for mutated in (b"", source + b"\n", bytes([source[0] ^ 1]) + source[1:]):
            with self.subTest(length=len(mutated)), self.assertRaisesRegex(
                    ValueError, "reconstructed challenge differs"):
                recheck(**good, reconstructed_challenge=mutated)
        with self.assertRaisesRegex(ValueError, "external digest"):
            recheck(**dict(good, report_sha256="0" * 64), reconstructed_challenge=source)

    def test_recheck_requires_external_pins_and_exact_record(self):
        good = self.evidence(self.run_adapter())
        for key, value in (("report_bytes", good["report_bytes"] + b" "),
                           ("report_sha256", "0" * 64), ("claim_id", "other"),
                           ("source_commit", None), ("source_commit", "b" * 40),
                           ("bindings_bytes", b'{"fixture":{},"fixture":{}}')):
            with self.subTest(key=key), self.assertRaises(ValueError):
                recheck(**dict(good, **{key: value}))
        for key, value in (("statement_digest", "1" * 64), ("config_sha256", ["1" * 64]),
                           ("config_sha256", "1" * 64)):
            bindings = json.loads(good["bindings_bytes"])
            bindings["fixture"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                recheck(**dict(good, bindings_bytes=json.dumps(bindings).encode()))
        record = json.loads(good["record_bytes"])
        record["verification"]["execution"]["exit_code"] = False
        with self.assertRaisesRegex(ValueError, "reconstructed export"):
            recheck(**dict(good, record_bytes=json.dumps(record).encode()))
        (self.root / "Solution.lean").write_text("-- changed")
        with self.assertRaisesRegex(ValueError, "manifest"):
            recheck(**good)

    def test_external_input_pair_recheck_is_explicit_and_additive(self):
        run = self.run_adapter()
        good = self.evidence(run)
        pair = dict(expected_project_manifest_sha256=run["project_source_manifest_sha256"],
                    expected_config_sha256=run["comparator_config"]["sha256"])
        original = recheck(**good)
        with patch("subprocess.Popen", side_effect=AssertionError):
            checked = recheck(**good, **pair)
        self.assertEqual(checked, dict(original, external_input_pins_checked=True,
            external_input_pins={"project_source_manifest_sha256": pair["expected_project_manifest_sha256"],
                                 "config_sha256": pair["expected_config_sha256"]}))
        for bad in ({"expected_project_manifest_sha256": pair["expected_project_manifest_sha256"]},
                    {"expected_config_sha256": pair["expected_config_sha256"]},
                    dict(pair, expected_config_sha256="F"*64),
                    dict(pair, expected_project_manifest_sha256="0"*64),
                    dict(pair, expected_config_sha256="0"*64)):
            with self.subTest(bad=bad), patch("subprocess.Popen", side_effect=AssertionError), self.assertRaises(ValueError):
                recheck(**good, **bad)

    def test_external_input_pair_refuses_coordinated_changed_solution(self):
        original_run = self.run_adapter()
        original = self.evidence(original_run)
        pair = dict(expected_project_manifest_sha256=original_run["project_source_manifest_sha256"],
                    expected_config_sha256=original_run["comparator_config"]["sha256"])
        path = self.root / "Solution.lean"
        path.write_bytes(path.read_bytes() + b"\n-- alternate submitted solution\n")
        changed_run = self.run_adapter()
        self.assertNotEqual(changed_run["project_source_manifest_sha256"], pair["expected_project_manifest_sha256"])
        self.assertEqual(changed_run["comparator_config"]["sha256"], pair["expected_config_sha256"])
        changed = dict(self.evidence(changed_run), bindings_bytes=original["bindings_bytes"], report_sha256=None)
        with patch("subprocess.Popen", side_effect=AssertionError):
            self.assertTrue(recheck(**changed)["consistent"])
            with self.assertRaisesRegex(ValueError, "project source manifest differs from external digest"):
                recheck(**changed, **pair)
            with self.assertRaisesRegex(ValueError, "project does not match the recorded source manifest"):
                recheck(**original, **pair)

    def test_recheck_refuses_rehashed_summary(self):
        good = self.evidence(self.run_adapter())
        run = json.loads(good["report_bytes"])
        run["comparator_report"] = {"judgement": "accepted"}
        raw = json.dumps(run).encode()
        digest = hashlib.sha256(raw).hexdigest()
        record = json.loads(good["record_bytes"])
        record["record_id"] = "cvr:lean:" + digest
        record["verification"]["report"]["sha256"] = digest
        with self.assertRaisesRegex(ValueError, "status conflicts"):
            recheck(**dict(good, report_bytes=raw, report_sha256=digest,
                           record_bytes=json.dumps(record).encode()))

    def test_preserves_status_and_exact_report_bytes(self):
        for judgement, code, config, status in (
            ("accepted", 0, "comparator.json", "ACCEPTED"),
            ("failure", 1, "comparator-bad.json", "REJECTED"),
            ("could_not_run", 2, "comparator.json", "INCONCLUSIVE"),
        ):
            with self.subTest(status=status):
                run = self.run_adapter(judgement, code, config)
                raw = (json.dumps(run, indent=2) + "\n").encode()
                record = export_record(raw, self.root, "claim-fixture", source_commit="a" * 40)
                self.assertEqual(export_record(raw, self.root, "claim-fixture")["record_id"],
                                 record["record_id"])
                v = record["verification"]
                self.assertEqual(v["status"], status)
                self.assertEqual(v["report"]["sha256"], hashlib.sha256(raw).hexdigest())
                self.assertEqual(record["claim"]["statement_digest"],
                                 hashlib.sha256((self.root / "Challenge.lean").read_bytes()).hexdigest())
                self.assertEqual([s["path"] for s in v["subject"] if s["role"] == "solution"],
                                 [run["comparator_config"]["solution_source_path"]])
                self.assertNotIn("claim_outcome", record)
                self.assertEqual(record["limitations"], run["limitations"])

    def test_export_refuses_duplicate_verdict_and_missing_truncation_flag(self):
        run = self.run_adapter()
        raw = b'{"status":"INCONCLUSIVE",' + json.dumps(run).encode()[1:]
        with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
            export_record(raw, self.root, "claim-fixture")
        run["stdout_truncated"] = None
        with self.assertRaisesRegex(ValueError, "status conflicts"):
            export_record(json.dumps(run).encode(), self.root, "claim-fixture")

    def test_rejects_tampered_result(self):
        for key, value in (("claim_outcome", "PROVED"), ("status", "REJECTED"),
                           ("command", ["lake"]), ("started_at", "invalid"),
                           ("project_source_manifest_sha256", "0" * 64)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                run = self.run_adapter()
                run[key] = value
                export_record(json.dumps(run).encode(), self.root, "claim-fixture")

    def test_cannot_export_summary_only_acceptance(self):
        run = self.run_adapter()
        run["comparator_report"] = {"judgement": "accepted"}
        with self.assertRaisesRegex(ValueError, "status conflicts"):
            export_record(json.dumps(run).encode(), self.root, "claim-fixture")

    def test_cannot_export_kernel_failure_as_rejection(self):
        run = self.run_adapter("failure", 1)
        run["comparator_report"]["report"] = {"kernel_reports": {"nanoda": {"judgement": "failure"}}}
        with self.assertRaisesRegex(ValueError, "status conflicts"):
            export_record(json.dumps(run).encode(), self.root, "claim-fixture")
        run["status"] = "INCONCLUSIVE"
        record = export_record(json.dumps(run).encode(), self.root, "claim-fixture")
        self.assertEqual(record["verification"]["status"], "INCONCLUSIVE")

    def test_rejects_changed_project(self):
        raw = json.dumps(self.run_adapter()).encode()
        (self.root / "Solution.lean").write_text("-- changed\n")
        with self.assertRaisesRegex(ValueError, "manifest"):
            export_record(raw, self.root, "claim-fixture")
