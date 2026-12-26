"""Real CLI-level tests of the typed local verification plan."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from axiom.validate import SCHEMA_PATH

ROOT = Path(__file__).resolve().parents[1]
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def cli(*args):
    return subprocess.run([sys.executable, "-m", "axiom.verification_plan", *map(str, args)],
                          capture_output=True, text=True, timeout=30)

class PlanTests(unittest.TestCase):
    def setUp(self):
        self.work = tempfile.TemporaryDirectory()
        self.addCleanup(self.work.cleanup)
        self.root = Path(self.work.name)
        shutil.copytree(ROOT / "examples/minimal", self.root / "bundle")
        shutil.copytree(ROOT / "examples/exact-pairs", self.root / "pairs")
        p = self.root / "pairs"
        completed = subprocess.run([sys.executable, "-m", "axiom.exact_cli", "run",
                                    str(p / "reference.json"), str(p / "candidate.json"),
                                    "--statement", str(p / "statement.txt"), "--claim-id", "exact-fixture",
                                    "--expected-count", "2", "--expected-keys", str(p / "expected-keys.json"),
                                    "--output-dir", str(self.root / "replay")],
                                   capture_output=True, text=True)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.plan = {"format": "AXIOM-CHECK-PLAN/0.1", "plan_id": "fixture-plan",
                     "steps": [
                         {"id": "bundle", "method": "validate-bundle", "bundle": "bundle",
                          "manifest_sha256": sha(self.root / "bundle/bundle.json"),
                          "schema_sha256": sha(SCHEMA_PATH), "expected_bundle_id":
                              json.loads((self.root / "bundle/bundle.json").read_text())["bundle_id"]},
                         {"id": "exact", "method": "replay-exact", "artifacts": {
                              name: {"path": filename, "sha256": sha(self.root / filename)}
                              for name, filename in {
                                  "reference": "pairs/reference.json", "candidate": "pairs/candidate.json",
                                  "statement": "pairs/statement.txt", "expected_keys": "pairs/expected-keys.json",
                                  "record": "replay/record.json", "report": "replay/report.json"}.items()},
                          "claim_id": "exact-fixture", "claim_kind": "axiom_claim",
                          "expected_count": 2, "expected_status": "REJECTED"}]}

    def write(self, plan=None):
        target = self.root / "plan.json"
        target.write_text(json.dumps(self.plan if plan is None else plan))
        return target

    def execute(self, plan=None, *extra):
        target = self.write(plan)
        return cli(target, "--root", self.root, "--plan-sha256", sha(target), *extra)

    def rejected(self, result, detail=None):
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertNotIn("Traceback", result.stderr)
        if detail:
            self.assertIn(detail, result.stderr)

    def test_real_bundle_and_exact_plan_replay(self):
        result = self.execute()
        self.assertEqual(result.returncode, 0, result.stderr)
        parsed = json.loads(result.stdout)
        self.assertEqual(parsed["format"], "AXIOM-CHECK-PLAN-RESULT/0.1")
        self.assertEqual(parsed["plan_sha256"], sha(self.root / "plan.json"))
        self.assertEqual(parsed["status"], "ALL_EXPECTATIONS_MET")
        self.assertFalse(parsed["truth_established"])
        self.assertFalse(parsed["canonical_promotion_authorized"])
        self.assertEqual([x["id"] for x in parsed["steps"]], ["bundle", "exact"])
        self.assertEqual(parsed["steps"][0]["envelope"]["status"], "VALIDATED")
        self.assertEqual(parsed["steps"][1]["envelope"]["status"], "CONSISTENT")
        self.assertEqual(parsed["steps"][1]["envelope"]["result"]["recorded_status"], "REJECTED")

    def test_saved_report_recomputed_not_only_shape(self):
        result = self.execute()
        self.assertEqual(result.returncode, 0, result.stderr)
        saved = self.root / "saved.json"
        saved.write_text(result.stdout)
        replay = self.execute(None, "--compare-report", saved)
        self.assertEqual(replay.returncode, 0, replay.stderr)
        self.assertEqual(replay.stdout, result.stdout)
        forged = json.loads(result.stdout)
        forged["steps"][1]["envelope"]["result"]["recorded_status"] = "ACCEPTED"
        saved.write_text(json.dumps(forged))
        self.rejected(self.execute(None, "--compare-report", saved), "saved report differs")

    def test_independent_plan_pin_and_nested_artifact_pin(self):
        target = self.write()
        self.rejected(cli(target, "--root", self.root, "--plan-sha256", "0" * 64), "plan digest")
        path = self.root / "pairs/candidate.json"
        path.write_bytes(path.read_bytes() + b"\n")
        self.rejected(self.execute(), "artifact digest")

    def test_reject_unknown_method_duplicate_step_and_bad_status(self):
        for changed in (
            lambda p: p["steps"][1].update(method="execute-code"),
            lambda p: p["steps"][1].update(id="bundle"),
            lambda p: p["steps"][1].update(expected_status="ACCEPTED"),
            lambda p: p["steps"][1].update(unexpected="ignored"),
            lambda p: p.update(format="AXIOM-CHECK-PLAN/8.0"),
        ):
            plan = copy.deepcopy(self.plan)
            changed(plan)
            self.rejected(self.execute(plan))

    def test_path_escape_dot_and_parent_symlink(self):
        outside = self.root / "link"
        outside.symlink_to(self.root / "pairs", target_is_directory=True)
        for path in ("../pairs/candidate.json", "pairs/./candidate.json", "/etc/passwd",
                     "link/candidate.json", "pairs//candidate.json"):
            plan = copy.deepcopy(self.plan)
            plan["steps"][1]["artifacts"]["candidate"]["path"] = path
            self.rejected(self.execute(plan))

    def test_plan_member_duplicate_and_late_failure_no_partial_result(self):
        target = self.write()
        target.write_text(target.read_text().replace('"plan_id":', '"plan_id":"fake","plan_id":', 1))
        self.rejected(cli(target, "--root", self.root, "--plan-sha256", sha(target)))
        self.plan["steps"][1]["expected_status"] = "ACCEPTED"
        self.rejected(self.execute())

    @unittest.skipIf(importlib.util.find_spec("z3"), "exercise missing optional backend in base installation")
    def test_missing_solver_fails_entire_plan(self):
        formula = self.root / "contradiction.smt2"
        formula.write_text("(assert false)\n")
        self.plan["steps"].append({"id": "solver", "method": "check-smt2",
                                   "artifact": {"path": formula.name, "sha256": sha(formula)},
                                   "timeout_ms": 1000, "solver_version": "4.16.0",
                                   "expected_status": "UNSAT"})
        self.rejected(self.execute(), "step solver failed")

    def test_wrong_bundle_identity_schema_and_fractional_count(self):
        for changed in (
            lambda p: p["steps"][0].update(expected_bundle_id="fake"),
            lambda p: p["steps"][0].update(schema_sha256="0" * 64),
            lambda p: p["steps"][1].update(expected_count=2.0),
            lambda p: p["steps"].extend(copy.deepcopy(p["steps"] * 4)),
        ):
            plan = copy.deepcopy(self.plan)
            changed(plan)
            self.rejected(self.execute(plan))

    @unittest.skipUnless(importlib.util.find_spec("z3"), "optional Z3 not installed")
    def test_real_smt_added_to_plan_and_replayed(self):
        import z3
        formula = self.root / "contradiction.smt2"
        formula.write_text("(declare-const x Int) (assert (> x 4)) (assert (< x 0))\n")
        self.plan["steps"].append({"id": "solver", "method": "check-smt2",
                                   "artifact": {"path": formula.name, "sha256": sha(formula)},
                                   "timeout_ms": 1000, "solver_version": z3.get_version_string(),
                                   "expected_status": "UNSAT"})
        result = self.execute()
        self.assertEqual(result.returncode, 0, result.stderr)
        actual = json.loads(result.stdout)
        self.assertEqual(actual["steps"][2]["envelope"]["status"], "UNSAT")
        self.assertEqual(actual["steps"][2]["envelope"]["result"]["backend_version"],
                         z3.get_version_string())
        saved = self.root / "saved.json"
        saved.write_text(result.stdout)
        self.assertEqual(self.execute(None, "--compare-report", saved).stdout, result.stdout)
        self.plan["steps"][2]["expected_status"] = "SAT"
        self.rejected(self.execute())
