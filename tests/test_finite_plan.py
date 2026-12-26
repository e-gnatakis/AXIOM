"""Actual finite check integration with versioned local checks and plans."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from axiom.finite_check import FINITE_SCHEMA
from axiom.local_check import validate_result_envelope

ROOT = Path(__file__).resolve().parents[1]
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def cli(module, *args):
    return subprocess.run([sys.executable, "-m", module, *map(str, args)],
                          capture_output=True, text=True, timeout=30)

class FinitePlanTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.work = Path(work.name)
        self.root = ROOT / "examples"
        self.schema_pin = sha(FINITE_SCHEMA)
        self.plan = json.loads((self.root / "check-plan/plan.json").read_bytes())
        self.plan["steps"] = self.plan["steps"][:2]  # no optional solver needed
        self.plan["format"] = "AXIOM-CHECK-PLAN/0.2"
        for status in ("ACCEPTED", "REJECTED", "INCONCLUSIVE"):
            rel = f"finite-assertion/{status.lower()}.json"
            path = self.root / rel
            self.plan["steps"].append({"id": status.lower(), "method": "check-finite",
                                      "artifact": {"path": rel, "sha256": sha(path)},
                                      "schema_sha256": self.schema_pin,
                                      "claim_id": json.loads(path.read_bytes())["claim_id"],
                                      "expected_status": status})

    def plan_run(self, plan=None, *extra):
        path = self.work / "plan.json"
        path.write_text(json.dumps(self.plan if plan is None else plan))
        return cli("axiom.verification_plan", path, "--root", self.root,
                   "--plan-sha256", sha(path), *extra)

    def finite_run(self, status="REJECTED", *, schema_pin=None, claim_id=None, extra=()):
        path = self.root / f"finite-assertion/{status.lower()}.json"
        return cli("axiom.local_check", "check-finite", path, "--input-sha256", sha(path),
                   "--schema-sha256", self.schema_pin if schema_pin is None else schema_pin,
                   "--claim-id", json.loads(path.read_bytes())["claim_id"] if claim_id is None else claim_id,
                   "--expect-status", status, *extra)

    def rejected(self, result):
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertNotIn("Traceback", result.stderr)

    def test_mixed_actual_plan_and_replay(self):
        result = self.plan_run()
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["format"], "AXIOM-CHECK-PLAN-RESULT/0.2")
        envelopes = [entry["envelope"] for entry in report["steps"]]
        self.assertEqual([x["status"] for x in envelopes],
                         ["VALIDATED", "CONSISTENT", "ACCEPTED", "REJECTED", "INCONCLUSIVE"])
        self.assertEqual([x["format"] for x in envelopes[:2]], ["AXIOM-LOCAL-CHECK/0.1"]*2)
        self.assertEqual([x["format"] for x in envelopes[2:]], ["AXIOM-LOCAL-CHECK/0.2"]*3)
        self.assertEqual(envelopes[3]["result"]["counterexample"]["assignment"], {"x": -1,"y":1})
        self.assertFalse(envelopes[4]["result"]["formal_assertion_established"])
        saved = self.work / "saved.json"; saved.write_text(result.stdout)
        self.assertEqual(self.plan_run(None, "--compare-report", saved).stdout, result.stdout)
        report["steps"][3]["envelope"]["result"]["counterexample"]["assignment"]["x"] = 0
        saved.write_text(json.dumps(report))
        self.rejected(self.plan_run(None, "--compare-report", saved))

    def test_v01_rejects_new_method_and_preserves_old_output_version(self):
        plan = copy.deepcopy(self.plan)
        plan["format"] = "AXIOM-CHECK-PLAN/0.1"
        self.rejected(self.plan_run(plan))
        plan["steps"] = plan["steps"][:2]
        result = self.plan_run(plan)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["format"], "AXIOM-CHECK-PLAN-RESULT/0.1")

    def test_finite_router_and_independent_pins(self):
        result = self.finite_run()
        self.assertEqual(result.returncode, 0, result.stderr)
        envelope = json.loads(result.stdout)
        self.assertEqual(envelope["format"], "AXIOM-LOCAL-CHECK/0.2")
        self.assertEqual(envelope["status"], "REJECTED")
        validate_result_envelope(envelope)
        saved = self.work / "saved.json"; saved.write_text(result.stdout)
        self.assertEqual(self.finite_run(extra=("--compare-envelope",saved)).stdout, result.stdout)
        self.rejected(self.finite_run(schema_pin="0"*64))
        self.rejected(self.finite_run(claim_id="wrong"))
        envelope["result"]["counterexample"]["conclusion_lhs"] = 9
        saved.write_text(json.dumps(envelope))
        self.rejected(self.finite_run(extra=("--compare-envelope",saved)))

    def test_invalid_finite_plan_pins_identity_status_follow_fail_closed(self):
        for mutate in (
            lambda p: p["steps"][2].update(schema_sha256="0"*64),
            lambda p: p["steps"][2].update(claim_id="another"),
            lambda p: p["steps"][2].update(expected_status="REJECTED"),
            lambda p: p["steps"][2]["artifact"].update(sha256="0"*64),
            lambda p: p["steps"][2]["artifact"].update(path="../accepted.json"),
        ):
            plan = copy.deepcopy(self.plan)
            mutate(plan)
            self.rejected(self.plan_run(plan))

    def test_finite_envelope_shape_and_cross_invariants(self):
        result = self.finite_run()
        self.assertEqual(result.returncode, 0, result.stderr)
        envelope = json.loads(result.stdout)
        for mutate in (
            lambda d: d["result"]["counts"].update(applicable=0),
            lambda d: d["result"].update(formal_assertion_established=True),
            lambda d: d["result"].update(counterexample=None),
            lambda d: d["result"].update(assertion_sha256="0"*64),
            lambda d: d["result"].update(claim_outcome="PROVED"),
            lambda d: d.update(status="ACCEPTED"),
            lambda d: d["provenance"]["inputs"][0].update(extra="ignored"),
            lambda d: d["provenance"]["inputs"][0].update(sha256="0"*64),
            lambda d: d["result"]["counts"].update(domain=15.0),
            lambda d: d["result"]["counterexample"]["assignment"].update(x=1.0),
        ):
            forged = copy.deepcopy(envelope); mutate(forged)
            with self.assertRaises((ValueError, __import__("jsonschema").ValidationError)):
                validate_result_envelope(forged)
