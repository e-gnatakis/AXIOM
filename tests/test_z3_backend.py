import unittest
from unittest.mock import patch

import z3

from axiom.backends.z3 import Z3AdapterError, solve_smt2


class Z3AdapterTests(unittest.TestCase):
    def test_sat_returns_model_and_input_provenance(self):
        source = "(declare-const x Int)\n(assert (> x 4))"
        result = solve_smt2(source)
        self.assertEqual(result["status"], "SAT")
        self.assertIn("x", result["model"])
        self.assertEqual(len(result["input_sha256"]), 64)
        self.assertEqual(result["backend_version"], z3.get_version_string())
        self.assertIsNone(result["axiom_outcome"])

    def test_unsat_is_not_promoted_to_axiom_proved(self):
        source = "(declare-const x Int)\n(assert (> x 4))\n(assert (< x 0))"
        result = solve_smt2(source)
        self.assertEqual(result["status"], "UNSAT")
        self.assertIsNone(result["model"])
        self.assertIsNone(result["axiom_outcome"])
        self.assertIn("does not by itself prove", result["semantics"])

    def test_unknown_preserves_solver_reason(self):
        fake_solver = unittest.mock.Mock()
        fake_solver.check.return_value = z3.unknown
        fake_solver.reason_unknown.return_value = "timeout"
        with patch("z3.Solver", return_value=fake_solver):
            result = solve_smt2("(assert true)")
        self.assertEqual(result["status"], "UNKNOWN")
        self.assertEqual(result["reason_unknown"], "timeout")

    def test_malformed_smtlib_is_rejected(self):
        with self.assertRaisesRegex(Z3AdapterError, "invalid SMT-LIB"):
            solve_smt2("(assert (> x 1)")

    def test_input_size_limit_is_enforced(self):
        with self.assertRaisesRegex(Z3AdapterError, "exceeds"):
            solve_smt2("(assert true)", max_input_bytes=2)

    def test_timeout_bounds_are_enforced(self):
        with self.assertRaisesRegex(Z3AdapterError, "timeout_ms"):
            solve_smt2("(assert true)", timeout_ms=0)
        with self.assertRaisesRegex(Z3AdapterError, "timeout_ms"):
            solve_smt2("(assert true)", timeout_ms=60_001)

    def test_non_string_input_is_rejected(self):
        with self.assertRaisesRegex(Z3AdapterError, "must be a string"):
            solve_smt2(42)


if __name__ == "__main__":
    unittest.main()
