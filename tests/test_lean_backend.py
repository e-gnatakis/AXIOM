import json
import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from lean_reports import report_for
from axiom.backends.lean import (
    comparator_status,
    _manifest_digest, _source_manifest,
    LeanAdapterError,
    verify_lean_project,
    inspect_lean_project,
    main,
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


    def pins(self, config_file="comparator.json"):
        inspection = inspect_lean_project(self.root, config_file=config_file)
        return {
            "expected_project_manifest_sha256": inspection["project_source_manifest_sha256"],
            "expected_config_sha256": inspection["comparator_config"]["sha256"],
        }

    def test_paired_pins_pass_and_are_reported(self):
        pins = self.pins()
        with patch("axiom.backends.lean.subprocess.Popen",
                   side_effect=self.fake_popen(self.report())) as popen:
            result = verify_lean_project(self.root, **pins)
        popen.assert_called_once()
        self.assertEqual(result["status"], "ACCEPTED")
        self.assertEqual(result["input_pins"], dict(pins, matched_before_execution=True))

    def test_wrong_config_with_same_project_pin_never_runs(self):
        config = json.loads((self.root / "comparator.json").read_bytes())
        config["theorem_names"] = ["other"]
        (self.root / "alternate.json").write_text(json.dumps(config))
        pins = self.pins()
        self.assertEqual(pins["expected_project_manifest_sha256"],
                         self.pins("alternate.json")["expected_project_manifest_sha256"])
        with patch("axiom.backends.lean.subprocess.Popen") as popen:
            with self.assertRaisesRegex(LeanAdapterError, "configuration differs"):
                verify_lean_project(self.root, config_file="alternate.json", **pins)
        popen.assert_not_called()

    def test_changed_source_with_valid_config_pin_never_runs(self):
        pins = self.pins()
        (self.root / "Solution.lean").write_text("theorem t : True := by trivial\n")
        with patch("axiom.backends.lean.subprocess.Popen") as popen:
            with self.assertRaisesRegex(LeanAdapterError, "manifest differs"):
                verify_lean_project(self.root, **pins)
        popen.assert_not_called()

    def test_bad_or_unpaired_pins_never_run(self):
        for pins in ({"expected_config_sha256": "0" * 64},
                     {"expected_project_manifest_sha256": "0" * 64},
                     {"expected_project_manifest_sha256": "0" * 64, "expected_config_sha256": "A" * 64},
                     {"expected_project_manifest_sha256": "", "expected_config_sha256": "0" * 64},
                     {"expected_project_manifest_sha256": True, "expected_config_sha256": "0" * 64}):
            with self.subTest(pins=pins), patch("axiom.backends.lean.subprocess.Popen") as popen:
                with self.assertRaises(LeanAdapterError):
                    verify_lean_project(self.root, **pins)
                popen.assert_not_called()

    def test_alias_or_uncovered_config_fails_before_launch(self):
        (self.root / "config").write_bytes((self.root / "comparator.json").read_bytes())
        (self.root / ".git").mkdir()
        (self.root / ".git" / "hidden.json").write_bytes((self.root / "comparator.json").read_bytes())
        for config in ("./comparator.json", "../outside.json", "/tmp/other.json",
                       "sub//comparator.json", ".git/hidden.json", "config"):
            with self.subTest(config=config), patch("axiom.backends.lean.subprocess.Popen") as popen:
                with self.assertRaises(LeanAdapterError):
                    verify_lean_project(self.root, config_file=config)
                with self.assertRaises(LeanAdapterError):
                    inspect_lean_project(self.root, config_file=config)
                popen.assert_not_called()

    def test_symlink_config_fails_before_launch(self):
        (self.root / "linked.json").symlink_to(self.root / "comparator.json")
        with patch("axiom.backends.lean.subprocess.Popen") as popen:
            with self.assertRaisesRegex(LeanAdapterError, "symlink"):
                verify_lean_project(self.root, config_file="linked.json")
            with self.assertRaisesRegex(LeanAdapterError, "symlink"):
                inspect_lean_project(self.root, config_file="linked.json")
        popen.assert_not_called()

    def raw_pins(self):
        manifest = _source_manifest(self.root)
        hashes = {item["path"]: item["sha256"] for item in manifest}
        return dict(expected_project_manifest_sha256=_manifest_digest(manifest),
                    expected_config_sha256=hashes["comparator.json"])

    def test_path_locks_cannot_prepare_or_pass_paired_pins(self):
        # Shape emitted by Lake 4.37.0 for [[require]] path = "../dep".
        package = {"type": "path", "scope": "", "name": "dep",
                   "manifestFile": "lake-manifest.json", "inherited": False,
                   "dir": "../dep", "copy": False, "configFile": "lakefile.toml"}
        for directory in ("../dep", "inside/dep", "/absolute/dep", ".lake/packages/dep"):
            with self.subTest(directory=directory):
                (self.root / "lake-manifest.json").write_text(json.dumps({
                    "version": "1.3.0", "packages": [dict(package, dir=directory)]
                }))
                with patch("subprocess.Popen", side_effect=AssertionError) as launch:
                    with self.assertRaisesRegex(LeanAdapterError, "path dependencies"):
                        inspect_lean_project(self.root)
                    with self.assertRaisesRegex(LeanAdapterError, "path dependencies"):
                        verify_lean_project(self.root, **self.raw_pins())
                    launch.assert_not_called()
        # Unpinned execution deliberately retains its legacy behavior and fields.
        with patch("subprocess.Popen", side_effect=self.fake_popen(self.report())):
            result = verify_lean_project(self.root)
        self.assertEqual(result["status"], "ACCEPTED")
        self.assertNotIn("input_pins", result)

    def test_paired_input_dependency_manifest_requires_unambiguous_shape(self):
        for manifest in ([], {}, {"packages": None}, {"packages": {}},
                         {"packages": [None]}, {"packages": [{}]},
                         {"packages": [{"type": "PATH"}]},
                         {"packages": [{"type": "git"}]},
                         {"packages": [{"type": "git", "rev": "main"}]}):
            (self.root / "lake-manifest.json").write_text(json.dumps(manifest))
            with self.subTest(manifest=manifest), patch("subprocess.Popen", side_effect=AssertionError) as launch:
                with self.assertRaisesRegex(LeanAdapterError, "pinned"):
                    inspect_lean_project(self.root)
                with self.assertRaisesRegex(LeanAdapterError, "pinned"):
                    verify_lean_project(self.root, **self.raw_pins())
                launch.assert_not_called()
        # Match the package's type, never substring search on its other fields.
        (self.root / "lake-manifest.json").write_text(json.dumps({"packages": [
            {"type": "git", "name": "path", "url": "https://example.invalid/path",
             "rev": "a" * 40}]}))
        self.assertEqual(inspect_lean_project(self.root)["status"], "INSPECTED")
        with patch("subprocess.Popen", side_effect=self.fake_popen(self.report())):
            result = verify_lean_project(self.root, **self.raw_pins())
        self.assertIn("input_pins", result)

    def test_inspection_is_read_only_without_environment_dependencies(self):
        (self.root / ".lake").mkdir()
        with patch("axiom.backends.lean.subprocess.Popen") as popen, \
                patch("axiom.backends.lean.shutil.which", return_value=None) as which:
            report = inspect_lean_project(self.root)
        popen.assert_not_called()
        which.assert_not_called()
        self.assertEqual(report["status"], "INSPECTED")
        self.assertFalse(report["workspace_clean"])
        for flag in ("proofs_executed", "execution_environment_checked", "independent_pins_checked",
                     "producer_authenticated", "truth_established"):
            self.assertIs(report[flag], False)
        self.assertEqual(report["comparator_config"]["theorem_names"], ["t"])

    def test_cli_inspection_and_pin_rejection_do_not_execute(self):
        with patch("axiom.backends.lean.subprocess.Popen") as popen, contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main([str(self.root), "--inspect"]), 0)
        popen.assert_not_called()
        report = json.loads(out.getvalue())
        self.assertFalse(report["proofs_executed"])
        with patch("axiom.backends.lean.subprocess.Popen") as popen, contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main([str(self.root), "--expected-project-manifest-sha256",
                                   report["project_source_manifest_sha256"], "--expected-config-sha256", "0" * 64]), 2)
        popen.assert_not_called()
        self.assertEqual(json.loads(out.getvalue())["status"], "INCONCLUSIVE")
        self.assertIn("configuration differs", json.loads(out.getvalue())["error"])


if __name__ == "__main__":
    unittest.main()
