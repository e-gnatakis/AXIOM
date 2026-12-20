import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from lean_reports import report_for
from axiom.backends.lean import (
    comparator_status,
    LeanAdapterError,
    verify_lean_project,
)


class FakeProcess:
    def __init__(self, exit_code=0, wait_side_effect=None):
        self.pid = 12345
        self.exit_code = exit_code
        self.wait_side_effect = wait_side_effect
        self.wait_calls = 0

    def wait(self, timeout=None):
        self.wait_calls += 1
        if self.wait_side_effect and self.wait_calls == 1:
            raise self.wait_side_effect
        return self.exit_code


class LeanAdapterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "lean-toolchain").write_text(
            "leanprover/lean4:v4.37.0\n", encoding="utf-8"
        )
        (self.root / "lakefile.toml").write_text(
            'name = "Fixture"\nversion = "0.1.0"\n', encoding="utf-8"
        )
        (self.root / "lake-manifest.json").write_text(
            json.dumps({"version": "1.1.0", "packages": []}), encoding="utf-8"
        )
        (self.root / "Challenge.lean").write_text(
            "theorem t : True := by sorry\n", encoding="utf-8"
        )
        (self.root / "Solution.lean").write_text(
            "theorem t : True := True.intro\n", encoding="utf-8"
        )
        (self.root / "comparator.json").write_text(
            json.dumps({
                "challenge_module": "Challenge",
                "solution_module": "Solution",
                "theorem_names": ["t"],
                "permitted_axioms": ["propext", "Quot.sound", "Classical.choice"],
            }),
            encoding="utf-8",
        )
        self.platform = patch("axiom.backends.lean.platform.system", return_value="Linux")
        self.euid = patch("axiom.backends.lean.os.geteuid", return_value=1000)
        self.which = patch(
            "axiom.backends.lean.shutil.which",
            side_effect=lambda name: f"/usr/bin/{name}",
        )
        self.platform.start()
        self.euid.start()
        self.which.start()
        self.addCleanup(self.platform.stop)
        self.addCleanup(self.euid.stop)
        self.addCleanup(self.which.stop)

    def tearDown(self):
        self.temp.cleanup()

    def fake_popen(self, report, exit_code=0, mutate=None, wait_side_effect=None):
        def factory(command, cwd, stdout, stderr, start_new_session):
            stdout.write(json.dumps(report).encode("utf-8"))
            if mutate:
                mutate()
            return FakeProcess(exit_code=exit_code, wait_side_effect=wait_side_effect)
        return factory

    def report(self, reject=None, path="comparator.json"):
        return report_for(json.loads((self.root / path).read_bytes()), reject)

    def test_duplicate_comparator_verdict_is_inconclusive(self):
        payload = b'{"judgement":"failure",' + json.dumps(self.report()).encode()[1:]

        def ambiguous(*args, stdout, **kwargs):
            stdout.write(payload)
            return FakeProcess()

        with patch("axiom.backends.lean.subprocess.Popen", side_effect=ambiguous):
            self.assertEqual(verify_lean_project(self.root)["status"], "INCONCLUSIVE")

    def test_partial_or_misdirected_success_is_inconclusive(self):
        config = json.loads((self.root / "comparator.json").read_bytes())
        valid = report_for(config)
        for key in valid["report"]:
            with self.subTest(missing=key):
                run = report_for(config)
                del run["report"][key]
                self.assertEqual(comparator_status(0, run, config), "INCONCLUSIVE")
        for kernel in valid["report"]["kernel_reports"]:
            run = report_for(config)
            del run["report"]["kernel_reports"][kernel]
            self.assertEqual(comparator_status(0, run, config), "INCONCLUSIVE")
        for field in ("version", "sandboxed"):
            run = report_for(config)
            del run[field]
            self.assertEqual(comparator_status(0, run, config), "INCONCLUSIVE")
        for name in ("compare_statements", "check_axioms", "build_solution"):
            run = report_for(config)
            run["report"][name]["judgement"] = "skipped"
            self.assertEqual(comparator_status(0, run, config), "INCONCLUSIVE")
        run = report_for(config)
        run["report"]["config"]["theorem_names"] = ["other"]
        self.assertEqual(comparator_status(0, run, config), "INCONCLUSIVE")
        self.assertEqual(comparator_status(0, {"judgement": "accepted"}, config), "INCONCLUSIVE")
        self.assertEqual(comparator_status(1, {"judgement": "rejected"}, config), "INCONCLUSIVE")

    def test_accepted_result_records_sources_and_keeps_claim_outcome_unmapped(self):
        with patch(
            "axiom.backends.lean.subprocess.Popen",
            side_effect=self.fake_popen(self.report()),
        ) as popen:
            result = verify_lean_project(self.root, timeout_seconds=30)

        self.assertEqual(result["status"], "ACCEPTED")
        self.assertEqual(result["backend_version"], "leanprover/lean4:v4.37.0")
        self.assertEqual(result["mode"], "paranoid")
        self.assertIsNone(result["claim_outcome"])
        self.assertIsNone(result["axiom_outcome"])
        self.assertEqual(result["comparator_config"]["theorem_names"], ["t"])
        self.assertEqual(result["comparator_config"]["challenge_source_path"], "Challenge.lean")
        self.assertEqual(len(result["comparator_config"]["challenge_source_sha256"]), 64)
        self.assertEqual(len(result["lake_manifest_sha256"]), 64)
        self.assertEqual(result["comparator_report"]["judgement"], "accepted")
        self.assertEqual(result["exit_code"], 0)
        self.assertEqual(
            popen.call_args.args[0][1:],
            ["comparator", "--paranoid", "--json"],
        )

    def test_rejected_custom_axiom_is_not_reported_as_proved(self):
        with patch(
            "axiom.backends.lean.subprocess.Popen",
            side_effect=self.fake_popen(self.report("check_axioms"), exit_code=1),
        ):
            result = verify_lean_project(self.root)
        self.assertEqual(result["status"], "REJECTED")
        self.assertIsNone(result["claim_outcome"])
        self.assertIsNone(result["axiom_outcome"])

    def test_failure_without_an_explicit_rejection_is_inconclusive(self):
        for stages in (
            {},
            {"build_solution": {"judgement": "failure"}},
            {"compare_statements": {"judgement": "success"},
             "check_axioms": {"judgement": "success"},
             "kernel_reports": {"nanoda": {"judgement": "failure"},
                                "Lean default": {"judgement": "success"}}},
        ):
            with self.subTest(stages=stages), patch(
                "axiom.backends.lean.subprocess.Popen",
                side_effect=self.fake_popen({"judgement": "failure", "report": stages}, exit_code=1),
            ):
                result = verify_lean_project(self.root)
                self.assertEqual(result["status"], "INCONCLUSIVE")
                self.assertIn("no reliable comparator verdict", result["error"])
                self.assertEqual(result["comparator_report"]["report"], stages)

    def test_statement_mismatch_is_rejected(self):
        report = self.report("compare_statements")
        with patch("axiom.backends.lean.subprocess.Popen", side_effect=self.fake_popen(report, exit_code=1)):
            self.assertEqual(verify_lean_project(self.root)["status"], "REJECTED")

    def test_exit_code_two_is_inconclusive(self):
        with patch(
            "axiom.backends.lean.subprocess.Popen",
            side_effect=self.fake_popen({"judgement": "could_not_run"}, exit_code=2),
        ):
            result = verify_lean_project(self.root)
        self.assertEqual(result["status"], "INCONCLUSIVE")

    def test_timeout_is_inconclusive_and_kills_process_group(self):
        from subprocess import TimeoutExpired

        timeout = TimeoutExpired(cmd=["lake", "comparator"], timeout=1)
        fake = FakeProcess(exit_code=-9, wait_side_effect=timeout)
        with patch(
            "axiom.backends.lean.subprocess.Popen",
            return_value=fake,
        ), patch("axiom.backends.lean.os.killpg") as killpg:
            result = verify_lean_project(self.root, timeout_seconds=1)
        self.assertEqual(result["status"], "INCONCLUSIVE")
        self.assertEqual(result["error"], "verification timed out")
        killpg.assert_called_once_with(12345, 9)

    def test_invalid_json_report_is_inconclusive(self):
        def factory(command, cwd, stdout, stderr, start_new_session):
            stdout.write(b"not-json")
            return FakeProcess(exit_code=0)
        with patch("axiom.backends.lean.subprocess.Popen", side_effect=factory):
            result = verify_lean_project(self.root)
        self.assertEqual(result["status"], "INCONCLUSIVE")
        self.assertIn("valid JSON", result["error"])

    def test_source_mutation_during_run_invalidates_result(self):
        def mutate():
            (self.root / "Solution.lean").write_text(
                "theorem t : True := by trivial\n", encoding="utf-8"
            )
        with patch(
            "axiom.backends.lean.subprocess.Popen",
            side_effect=self.fake_popen({"judgement": "accepted"}, mutate=mutate),
        ):
            result = verify_lean_project(self.root)
        self.assertEqual(result["status"], "INCONCLUSIVE")
        self.assertIn("changed during verification", result["error"])

    def test_existing_lake_directory_is_rejected(self):
        (self.root / ".lake").mkdir()
        with self.assertRaisesRegex(LeanAdapterError, "must be clean"):
            verify_lean_project(self.root)

    def test_wrong_toolchain_is_rejected(self):
        (self.root / "lean-toolchain").write_text("leanprover/lean4:stable\n", encoding="utf-8")
        with self.assertRaisesRegex(LeanAdapterError, "requires"):
            verify_lean_project(self.root)

    def test_missing_bubblewrap_is_rejected(self):
        with patch("axiom.backends.lean.shutil.which", side_effect=lambda name: None if name == "bwrap" else "/usr/bin/lake"):
            with self.assertRaisesRegex(LeanAdapterError, "bubblewrap"):
                verify_lean_project(self.root)

    def test_non_linux_platform_is_rejected(self):
        with patch("axiom.backends.lean.platform.system", return_value="Darwin"):
            with self.assertRaisesRegex(LeanAdapterError, "requires Linux"):
                verify_lean_project(self.root)

    def test_privileged_execution_is_rejected(self):
        with patch("axiom.backends.lean.os.geteuid", return_value=0):
            with self.assertRaisesRegex(LeanAdapterError, "privileged"):
                verify_lean_project(self.root)

    def test_sorry_axiom_cannot_be_permitted(self):
        config = json.loads((self.root / "comparator.json").read_text(encoding="utf-8"))
        config["permitted_axioms"].append("sorryAx")
        (self.root / "comparator.json").write_text(json.dumps(config), encoding="utf-8")
        with self.assertRaisesRegex(LeanAdapterError, "sorryAx is never permitted"):
            verify_lean_project(self.root)

    def test_invalid_module_name_is_rejected(self):
        config = json.loads((self.root / "comparator.json").read_text(encoding="utf-8"))
        config["solution_module"] = "../outside"
        (self.root / "comparator.json").write_text(json.dumps(config), encoding="utf-8")
        with self.assertRaisesRegex(LeanAdapterError, "invalid Lean module"):
            verify_lean_project(self.root)

    def test_config_override_is_passed_without_shell(self):
        config = json.loads((self.root / "comparator.json").read_text(encoding="utf-8"))
        config["solution_module"] = "SolutionBad"
        (self.root / "SolutionBad.lean").write_text(
            "axiom hidden : True\ntheorem t : True := hidden\n", encoding="utf-8"
        )
        (self.root / "comparator-bad.json").write_text(json.dumps(config), encoding="utf-8")
        with patch(
            "axiom.backends.lean.subprocess.Popen",
            side_effect=self.fake_popen(self.report("check_axioms", "comparator-bad.json"), exit_code=1),
        ) as popen:
            result = verify_lean_project(self.root, config_file="comparator-bad.json")
        self.assertEqual(result["status"], "REJECTED")
        self.assertIn("--config=comparator-bad.json", popen.call_args.args[0])


if __name__ == "__main__":
    unittest.main()
