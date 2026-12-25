import copy
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from argparse import Namespace

from axiom.local_check import check_smt, validate_result_envelope

HAS_Z3 = importlib.util.find_spec("z3") is not None


def cli(raw, status="SAT", timeout=1000, pin=None, extra=()):
    with tempfile.TemporaryDirectory() as work:
        path = Path(work)/"formula.smt2"
        path.write_bytes(raw)
        return subprocess.run([sys.executable, "-m", "axiom.local_check", "check-smt2", str(path),
                               "--input-sha256", pin or sha256(raw).hexdigest(),
                               "--timeout-ms", str(timeout), "--expect-status", status,
                               *extra], capture_output=True, text=True, timeout=15)


class SMTRouterTests(unittest.TestCase):
    def rejected(self, result):
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertNotIn("Traceback", result.stderr)

    @unittest.skipUnless(HAS_Z3, "requires installed optional Z3")
    def test_real_sat_and_unsat(self):
        for raw, status in ((b"(declare-const x Int) (assert (> x 4))", "SAT"),
                            (b"(declare-const x Int) (assert (> x 4)) (assert (< x 0))", "UNSAT")):
            result = cli(raw, status)
            self.assertEqual(result.returncode, 0, result.stderr)
            e = json.loads(result.stdout)
            validate_result_envelope(e)
            self.assertEqual(e["status"], status)
            self.assertIsNone(e["claim_outcome"])
            self.assertFalse(e["truth_established"])
            self.assertNotIn("model", e["result"])
            self.assertEqual(e["result"]["input_sha256"], sha256(raw).hexdigest())
            forged = copy.deepcopy(e)
            forged["result"]["expected_status"] = "UNKNOWN"
            with self.assertRaises(ValueError):
                validate_result_envelope(forged)

    @unittest.skipUnless(HAS_Z3, "requires installed optional Z3")
    def test_real_unknown_timeout_and_wrong_expected_status(self):
        # Unsatisfiable pigeonhole instance, deliberately solver-time-limited.
        n = 18
        rows = [f"(declare-const p{i}_{j} Bool)" for i in range(n) for j in range(n-1)]
        rows += ["(assert (or " + " ".join(f"p{i}_{j}" for j in range(n-1)) + "))" for i in range(n)]
        rows += [f"(assert (or (not p{i}_{j}) (not p{k}_{j})))" for j in range(n-1)
                 for i in range(n) for k in range(i+1,n)]
        result = cli("\n".join(rows).encode(), "UNKNOWN", 1)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["result"]["reason_unknown"], "timeout")
        self.rejected(cli(b"(assert true)", "UNSAT"))

    def test_bad_input_and_limits(self):
        for raw in (b"(assert true", b"(set-option :timeout 9999)", b"(check-sat-assuming ())",
                    b" "*1000001, b"(assert " + b"("*300+b"true"+b")"*300+b")"):
            self.rejected(cli(raw))
        self.rejected(cli(b"(assert true)", pin="0"*64))
        self.rejected(cli(b"(assert true)", timeout=0))
        self.rejected(cli(b"(assert true)", extra=("--compare-envelope", "fake.json")))

    @unittest.skipIf(HAS_Z3, "test requires absent dependency")
    def test_actual_missing_dependency(self):
        result = cli(b"(assert true)")
        self.rejected(result)
        self.assertIn("optional 'z3' extra", result.stderr)

    def test_worker_deadline_rejects_without_result(self):
        with tempfile.TemporaryDirectory() as work:
            p = Path(work)/"formula"
            p.write_bytes(b"(assert true)")
            args = Namespace(smt2=p, timeout_ms=1, input_sha256=sha256(p.read_bytes()).hexdigest(),
                             expect_status="SAT")
            with patch("axiom.local_check.subprocess.run", side_effect=subprocess.TimeoutExpired("worker", 5.001)):
                with self.assertRaisesRegex(ValueError, "wall-clock limit"):
                    check_smt(args)
