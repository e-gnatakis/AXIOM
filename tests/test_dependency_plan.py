"""Dependency-aware checks execute real archives; blocked nodes never run."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from axiom.verification_plan import run_plan, MAX_PLAN_BYTES
from jsonschema import ValidationError

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
PLANS = EXAMPLES / "check-plan"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class DependencyPlanTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.path = Path(work.name) / "plan.json"
        self.saved = Path(work.name) / "report.json"
        self.plan = json.loads((PLANS / "dependency-plan-v06.json").read_bytes())

    def write(self, plan=None):
        raw = json.dumps(self.plan if plan is None else plan).encode()
        self.path.write_bytes(raw)
        return sha(raw)

    def cli(self, plan=None, *extra):
        pin = self.write(plan)
        return subprocess.run([sys.executable, "-m", "axiom.verification_plan",
                               str(self.path), "--root", str(EXAMPLES), "--plan-sha256",
                               pin, *map(str, extra)], capture_output=True, text=True, timeout=30)

    def step(self, plan, step_id):
        return next(x for x in plan["steps"] if x["id"] == step_id)

    def rejected(self, result):
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertNotIn("Traceback", result.stderr)

    def test_real_mixed_and_all_executed_saved_replay(self):
        for name, code, count in (("dependency-plan-v06.json", 1, 5),
                                 ("dependency-plan-all-executed-v06.json", 0, 8)):
            plan = json.loads((PLANS/name).read_bytes())
            result = self.cli(plan)
            self.assertEqual(result.returncode, code, result.stderr)
            report = json.loads(result.stdout)
            self.assertEqual(report["counts"], {"executed": count, "not_run": 8-count})
            self.assertEqual([x["id"] for x in report["steps"]],
                             ["bundle", "archive-rejected", "rational-accepted",
                              "comparison", "rational-inconclusive", "polynomial-accepted",
                              "polynomial-rejected", "polynomial-inconclusive"])
            entries = {x["id"]: x for x in report["steps"]}
            self.assertEqual(entries["archive-rejected"]["envelope"]["status"], "CONSISTENT")
            self.assertEqual(entries["archive-rejected"]["decision_status"], "REJECTED")
            self.assertEqual(entries["rational-inconclusive"]["decision_status"], "INCONCLUSIVE")
            self.assertEqual(entries["polynomial-rejected"]["decision_status"], "REJECTED")
            self.assertEqual(entries["polynomial-rejected"]["state"], "EXECUTED")
            self.assertFalse(report["canonical_promotion_authorized"])
            self.assertFalse(report["truth_established"])
            if code:
                for step_id, observed in (("rational-accepted", "REJECTED"),
                                          ("comparison", "NOT_RUN"),
                                          ("polynomial-inconclusive", "INCONCLUSIVE")):
                    entry = entries[step_id]
                    self.assertIsNone(entry["envelope"])
                    self.assertEqual(entry["decision_status"], "NOT_RUN")
                    self.assertEqual(entry["blocked_by"][0]["observed_status"], observed)
            self.saved.write_text(result.stdout)
            again = self.cli(plan, "--compare-report", self.saved)
            self.assertEqual((again.returncode, again.stdout), (code, result.stdout))
            report["steps"][2]["decision_status"] = "VALIDATED"
            self.saved.write_text(json.dumps(report))
            self.rejected(self.cli(plan, "--compare-report", self.saved))

    def test_skipped_backends_not_called_and_ordered_multiple_blockers(self):
        step = self.step(self.plan, "polynomial-inconclusive")
        step["requires"].append({"step_id": "archive-rejected", "required_status": "ACCEPTED"})
        pin = self.write()
        with patch("axiom.verification_plan.check_exact", side_effect=AssertionError("blocked exact ran")):
            report = run_plan(self.path, EXAMPLES, pin)
        entry = report["steps"][-1]
        self.assertEqual(entry["id"], "polynomial-inconclusive")
        self.assertEqual([x["observed_status"] for x in entry["blocked_by"]],
                         ["INCONCLUSIVE", "REJECTED"])

    def test_graph_invalid_before_preflight(self):
        cases = [
            lambda p: self.step(p, "bundle")["requires"].append({"step_id": "comparison", "required_status":"REJECTED"}),
            lambda p: self.step(p, "bundle")["requires"].append({"step_id": "bundle", "required_status":"VALIDATED"}),
            lambda p: self.step(p, "comparison")["requires"].append({"step_id": "missing", "required_status":"ACCEPTED"}),
            lambda p: self.step(p, "comparison")["requires"].append({"step_id": "rational-accepted", "required_status":"REJECTED"}),
            lambda p: self.step(p, "comparison")["requires"].append({"step_id":"bundle", "required_status":"ACCEPTED"}),
            lambda p: self.step(p, "comparison")["requires"][0].update(required_status="CONSISTENT"),
            lambda p: self.step(p, "comparison")["requires"][0].update(required_status="NOT_RUN"),
            lambda p: p["steps"].append({**p["steps"][0], "id":"ninth"}),
            lambda p: p["steps"][1].update(id="bundle"),
            lambda p: p["steps"][0].pop("requires"),
            lambda p: p["steps"][0].update(requires=[{"step_id":"bundle","required_status":"VALIDATED","command":"false"}]),
            lambda p: p.update(format="AXIOM-CHECK-PLAN/0.5"),
        ]
        for change in cases:
            plan = copy.deepcopy(self.plan)
            change(plan)
            pin = self.write(plan)
            with patch("axiom.verification_plan.prepare_step", side_effect=AssertionError("preflight ran")):
                with self.assertRaises((ValueError, ValidationError)):
                    run_plan(self.path, EXAMPLES, pin)
        for raw in (b" "*(MAX_PLAN_BYTES+1), json.dumps(self.plan).encode()[:-1]):
            self.path.write_bytes(raw)
            with patch("axiom.verification_plan.prepare_step", side_effect=AssertionError("preflight ran")):
                with self.assertRaises(ValueError):
                    run_plan(self.path, EXAMPLES, sha(raw))

    def test_blocked_artifact_pins_and_executed_expectation_failure(self):
        wrong = copy.deepcopy(self.plan)
        self.step(wrong, "rational-accepted")["artifact"]["sha256"] = "0"*64
        self.rejected(self.cli(wrong))
        wrong = copy.deepcopy(self.plan)
        self.step(wrong, "archive-rejected")["expected_status"] = "ACCEPTED"
        self.rejected(self.cli(wrong))
