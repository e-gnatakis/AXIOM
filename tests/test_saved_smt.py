"""Actual offline SMT replay; comparison is not a proof or attestation."""
import copy
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from axiom.local_check import envelope, validate_result_envelope

HAS_Z3 = importlib.util.find_spec("z3") is not None


class SavedSMTTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.formula = self.root/"formula.smt2"
        self.formula.write_bytes(b"(assert true)")
        self.saved = self.root/"saved.json"

    def run_cli(self, status="SAT", timeout=1000, version=None, saved=False, extra=()):
        args = [sys.executable, "-m", "axiom.local_check", "check-smt2", str(self.formula),
                "--input-sha256", sha256(self.formula.read_bytes()).hexdigest(),
                "--timeout-ms", str(timeout), "--expect-status", status]
        if version is not None:
            args += ["--expect-solver-version", version]
        if saved:
            args += ["--compare-envelope", str(self.saved)]
        return subprocess.run(args + list(extra), capture_output=True, text=True, timeout=15)

    def rejected(self, result, detail=None):
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertNotIn("Traceback", result.stderr)
        if detail:
            self.assertIn(detail, result.stderr)

    @unittest.skipUnless(HAS_Z3, "requires installed optional Z3")
    def test_repeat_sat_and_unsat_and_reject_self_consistent_forgery(self):
        import z3
        version = z3.get_version_string()
        for source, status in ((b"(assert true)", "SAT"), (b"(assert false)", "UNSAT")):
            self.formula.write_bytes(source)
            initial = self.run_cli(status, version=version)
            self.assertEqual(initial.returncode, 0, initial.stderr)
            e = json.loads(initial.stdout)
            self.saved.write_text(json.dumps(e, sort_keys=True))
            replay = self.run_cli(status, version=version, saved=True)
            self.assertEqual(replay.returncode, 0, replay.stderr)
            self.assertEqual(json.loads(replay.stdout), e)
            self.rejected(self.run_cli(status, saved=True), "required")
            self.rejected(self.run_cli(status, version=version, timeout=1001, saved=True), "independently declared")
            forged = copy.deepcopy(e)
            forged["result"]["input_bytes"] += 1
            validate_result_envelope(forged)
            self.saved.write_text(json.dumps(forged))
            self.rejected(self.run_cli(status, version=version, saved=True), "recomputed result")
            forged = copy.deepcopy(e)
            forged["result"]["backend_version"] = "0.0.0"
            self.saved.write_text(json.dumps(forged))
            self.rejected(self.run_cli(status, version="0.0.0", saved=True), "actual solver version")
            self.saved.write_text(initial.stdout)
            self.formula.write_bytes(source+b" ")
            self.rejected(self.run_cli(status, version=version, saved=True), "independently declared")

    @unittest.skipUnless(HAS_Z3, "requires installed optional Z3")
    def test_actual_timeout_unknown_cannot_be_replayed_or_masquerade_as_sat(self):
        import z3
        n = 18
        rows = [f"(declare-const p{i}_{j} Bool)" for i in range(n) for j in range(n-1)]
        rows += ["(assert (or " + " ".join(f"p{i}_{j}" for j in range(n-1)) + "))" for i in range(n)]
        rows += [f"(assert (or (not p{i}_{j}) (not p{k}_{j})))" for j in range(n-1)
                 for i in range(n) for k in range(i+1,n)]
        self.formula.write_bytes("\n".join(rows).encode())
        version = z3.get_version_string()
        observed = self.run_cli("UNKNOWN", 1, version=version)
        self.assertEqual(observed.returncode, 0, observed.stderr)
        e = json.loads(observed.stdout)
        self.assertEqual(e["result"]["reason_unknown"], "timeout")
        self.saved.write_text(observed.stdout)
        self.rejected(self.run_cli("UNKNOWN", 1, version, True), "ineligible")
        self.rejected(self.run_cli("SAT", 1, version, True), "saved UNKNOWN")
        forged = copy.deepcopy(e)
        forged["status"] = forged["result"]["status"] = forged["result"]["expected_status"] = "SAT"
        forged["result"]["reason_unknown"] = None
        validate_result_envelope(forged)
        self.saved.write_text(json.dumps(forged))
        self.rejected(self.run_cli("SAT", 1, version, True), "runtime status UNKNOWN")

    def test_malformed_and_unsafe_saved_file(self):
        self.saved.write_text('{"format":0,"format":1}')
        self.rejected(self.run_cli(version="4.16.0", saved=True), "duplicate")
        self.saved.unlink()
        self.saved.symlink_to(self.formula)
        self.rejected(self.run_cli(version="4.16.0", saved=True))
        self.saved.unlink()
        if hasattr(os,"mkfifo"):
            os.mkfifo(self.saved)
            self.rejected(self.run_cli(version="4.16.0", saved=True))

    @unittest.skipIf(HAS_Z3, "requires absent dependency")
    def test_missing_dependency_during_saved_replay(self):
        raw = self.formula.read_bytes()
        digest = sha256(raw).hexdigest()
        result = dict(backend_version="4.16.0", status="SAT", input_sha256=digest,
                      input_bytes=len(raw), timeout_ms=1000, wall_timeout_ms=6000,
                      expected_status="SAT", reason_unknown=None, axiom_outcome=None,
                      semantics="Status applies only to the exact encoded SMT-LIB formula. UNSAT does not by itself prove a natural-language claim; SAT is a counterexample only when the submitted formula encodes the negation of that claim.")
        e = envelope("check-smt2", "SAT", {"backend":"AXIOM Z3 SMT-LIB check",
                    "inputs":[{"role":"smt2","sha256":digest}]}, result)
        validate_result_envelope(e)
        self.saved.write_text(json.dumps(e))
        self.rejected(self.run_cli(version="4.16.0", saved=True), "optional 'z3' extra")
