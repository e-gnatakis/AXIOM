"""Actual finite universal assertion checks through the local CLI."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


def run(*args):
    return subprocess.run([sys.executable, "-m", "axiom.finite_check", *map(str, args)],
                          capture_output=True, text=True, timeout=15)


class FiniteCheckTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.document = {
            "format": "AXIOM-FINITE-ASSERTION/0.1",
            "claim_id": "finite-example",
            "variables": [{"name": "x", "min": -2, "max": 2},
                          {"name": "y", "min": -1, "max": 1}],
            "assumptions": [{"terms": {"x": 1, "y": 1}, "op": "ge", "rhs": 0}],
            "conclusion": {"terms": {"x": 2, "y": 2}, "op": "ge", "rhs": 0},
        }

    def write(self, data=None):
        path = self.root / "assertion.json"
        path.write_text(json.dumps(self.document if data is None else data))
        return path, hashlib.sha256(path.read_bytes()).hexdigest()

    def check(self, data=None, *extra):
        path, pin = self.write(data)
        return run(path, "--input-sha256", pin, *extra)

    def rejected(self, result):
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertNotIn("Traceback", result.stderr)

    def test_exact_finite_exhaustion_and_counterexample(self):
        result = self.check(None, "--expect-status", "ACCEPTED")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], "ACCEPTED")
        self.assertEqual(report["counts"], {"domain": 15, "applicable": 9,
                                           "satisfying": 9, "violating": 0})
        self.assertIsNone(report["counterexample"])
        self.assertFalse(report["truth_established"])
        self.document["conclusion"]["op"] = "gt"
        broken = self.check(None, "--expect-status", "REJECTED")
        self.assertEqual(broken.returncode, 0, broken.stderr)
        evidence = json.loads(broken.stdout)
        self.assertEqual(evidence["counts"], {"domain": 15, "applicable": 9,
                                             "satisfying": 6, "violating": 3})
        self.assertEqual(evidence["counterexample"]["assignment"], {"x": -1, "y": 1})
        self.assertEqual(evidence["counterexample"]["conclusion_lhs"], 0)
        self.rejected(self.check(None, "--expect-status", "ACCEPTED"))

    def test_empty_assumptions_domain_is_inconclusive(self):
        self.document["assumptions"][0]["rhs"] = 20
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stderr)
        evidence = json.loads(result.stdout)
        self.assertEqual(evidence["status"], "INCONCLUSIVE")
        self.assertEqual(evidence["counts"]["applicable"], 0)
        self.assertIsNone(evidence["counterexample"])

    def test_real_saved_report_replay_and_tamper(self):
        result = self.check(None, "--expect-status", "ACCEPTED")
        self.assertEqual(result.returncode, 0, result.stderr)
        saved = self.root / "saved.json"
        saved.write_text(result.stdout)
        self.assertEqual(self.check(None, "--expect-status", "ACCEPTED", "--compare-report", saved).stdout,
                         result.stdout)
        self.rejected(self.check(None, "--compare-report", saved))
        forged = json.loads(result.stdout)
        forged["counts"]["applicable"] += 1
        saved.write_text(json.dumps(forged))
        self.rejected(self.check(None, "--expect-status", "ACCEPTED", "--compare-report", saved))

    def test_invalid_claims_fail_closed(self):
        for mutate in (
            lambda d: d["variables"].append(copy.deepcopy(d["variables"][0])),
            lambda d: d["variables"][0].update(min=3),
            lambda d: d["variables"][0].update(max=1000000),
            lambda d: d["variables"][0].update(max=2.0),
            lambda d: d["conclusion"]["terms"].update(z=1),
            lambda d: d["conclusion"]["terms"].update(x=0),
            lambda d: d["conclusion"]["terms"].update(x=True),
            lambda d: d["conclusion"]["terms"].update(x=1.0),
            lambda d: d["conclusion"].update(op="eval"),
            lambda d: d.update(unexpected="ignored"),
        ):
            candidate = copy.deepcopy(self.document)
            mutate(candidate)
            self.rejected(self.check(candidate))
        path, _ = self.write()
        self.rejected(run(path, "--input-sha256", "0"*64))
        path.write_text(path.read_text().replace('"claim_id":','"claim_id":"other","claim_id":'))
        self.rejected(run(path, "--input-sha256", hashlib.sha256(path.read_bytes()).hexdigest()))

    def test_exact_domain_limit_and_large_integer_evaluation(self):
        self.document["variables"] = [{"name": "x", "min": 0, "max": 9999}]
        self.document["assumptions"] = []
        self.document["conclusion"] = {"terms": {"x": 1}, "op": "ge", "rhs": 0}
        result = self.check(None, "--expect-status", "ACCEPTED")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["counts"]["applicable"], 10000)
        self.document["variables"][0]["max"] = 10000
        self.rejected(self.check())
        self.document["variables"] = [{"name": "x", "min": 10**9, "max": 10**9}]
        self.document["conclusion"] = {"terms": {"x": -(10**9)}, "op": "ge", "rhs": 0}
        result = self.check(None, "--expect-status", "REJECTED")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["counterexample"]["conclusion_lhs"], -(10**18))

    def test_all_comparison_operators(self):
        self.document["variables"] = [{"name":"x","min":1,"max":1}]
        self.document["assumptions"] = []
        for op, rhs in (("eq",1),("ne",0),("lt",2),("le",1),("gt",0),("ge",1)):
            self.document["conclusion"] = {"terms":{"x":1},"op":op,"rhs":rhs}
            result = self.check(None, "--expect-status", "ACCEPTED")
            self.assertEqual(result.returncode, 0, result.stderr)
