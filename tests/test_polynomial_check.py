"""Actual polynomial checker and independent scaled-integer nonlinear oracle."""
import copy
import hashlib
import itertools
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


def r(n,d=1):return {"num":n,"den":d}
def mon(coefficient,powers):return {"coefficient":coefficient,"powers":powers}
def cli(*args):
    return subprocess.run([sys.executable,"-m","axiom.polynomial_check",*map(str,args)],
                          capture_output=True,text=True,timeout=30)

class PolynomialTests(unittest.TestCase):
    def setUp(self):
        work=tempfile.TemporaryDirectory();self.addCleanup(work.cleanup);self.root=Path(work.name)
        self.doc={"format":"AXIOM-FINITE-POLYNOMIAL-ASSERTION/0.1","claim_id":"rectangle-grid",
                  "variables":[{"name":"x","min":r(0),"max":r(1),"step":r(1,4)},
                               {"name":"y","min":r(0),"max":r(1),"step":r(1,4)}],
                  "assumptions":[{"terms":[mon(r(1),{"x":1}),mon(r(1),{"y":1})],"op":"eq","rhs":r(1)}],
                  "conclusion":{"terms":[mon(r(1),{"x":1,"y":1})],"op":"le","rhs":r(1,4)}}
    def check(self,doc=None,*extra):
        path=self.root/"assertion.json";path.write_text(json.dumps(self.doc if doc is None else doc))
        return cli(path,"--input-sha256",hashlib.sha256(path.read_bytes()).hexdigest(),*extra)
    def rejected(self,result):
        self.assertEqual(result.returncode,2,result.stderr);self.assertEqual(result.stdout,"")
        self.assertNotIn("Traceback",result.stderr)

    def test_exact_rectangle_and_counterexample(self):
        actual=self.check(None,"--expect-status","ACCEPTED");self.assertEqual(actual.returncode,0,actual.stderr)
        report=json.loads(actual.stdout);self.assertEqual(report["counts"],{"domain":25,"applicable":5,"satisfying":5,"violating":0})
        self.assertTrue(report["formal_assertion_established"]);self.assertFalse(report["truth_established"])
        self.doc["conclusion"]["op"]="lt"
        actual=self.check(None,"--expect-status","REJECTED");self.assertEqual(actual.returncode,0,actual.stderr)
        report=json.loads(actual.stdout)
        self.assertEqual(report["counts"],{"domain":25,"applicable":5,"satisfying":4,"violating":1})
        self.assertEqual(report["counterexample"],{"assignment":{"x":r(1,2),"y":r(1,2)},
                                                   "assumption_lhs":[r(1)],"conclusion_lhs":r(1,4)})
        self.doc["assumptions"][0]["rhs"]=r(3)
        actual=self.check(None,"--expect-status","INCONCLUSIVE");self.assertEqual(actual.returncode,0,actual.stderr)
        report=json.loads(actual.stdout);self.assertEqual(report["counts"]["applicable"],0)
        self.assertFalse(report["formal_assertion_established"]);self.assertIsNone(report["counterexample"])

    def test_independent_scaled_integer_nonlinear_oracle(self):
        self.doc["variables"]=[{"name":"x","min":r(-1,2),"max":r(1,2),"step":r(1,2)},
                               {"name":"y","min":r(-1,3),"max":r(1,3),"step":r(1,3)}]
        self.doc["assumptions"]=[{"terms":[mon(r(1),{"x":1,"y":1})],"op":"ge","rhs":r(0)}]
        self.doc["conclusion"]={"terms":[mon(r(2,3),{"x":2,"y":1}),mon(r(-1,2),{"x":1,"y":2}),mon(r(1,5),{})],
                               "op":"eq","rhs":r(1,5)}
        def ratio(n,d):
            g=math.gcd(n,d);return r(n//g,d//g)
        ops={"eq":lambda a,b:a==b,"ne":lambda a,b:a!=b,"lt":lambda a,b:a<b,
             "le":lambda a,b:a<=b,"gt":lambda a,b:a>b,"ge":lambda a,b:a>=b}
        for op,threshold in itertools.product(ops,(36,40)):
            self.doc["conclusion"].update(op=op,rhs=ratio(threshold,180))
            expected={"domain":9,"applicable":0,"satisfying":0,"violating":0};first=None
            for x,y in itertools.product(range(-1,2),range(-1,2)):
                # x/2, y/3; use common integer denominator 180 independently.
                if x*y<0:continue
                lhs=10*x*x*y-5*x*y*y+36
                expected["applicable"]+=1
                if ops[op](lhs,threshold):expected["satisfying"]+=1
                else:
                    expected["violating"]+=1
                    if first is None:first={"assignment":{"x":ratio(x,2),"y":ratio(y,3)},
                                           "assumption_lhs":[ratio(x*y,6)],"conclusion_lhs":ratio(lhs,180)}
            actual=self.check();self.assertEqual(actual.returncode,0,actual.stderr)
            actual=json.loads(actual.stdout)
            self.assertEqual(actual["counts"],expected);self.assertEqual(actual["counterexample"],first)

    def test_limits_and_saved_replay(self):
        self.doc["variables"]=[{"name":"x","min":r(0),"max":r(1999,2000),"step":r(1,2000)}]
        self.doc["assumptions"]=[];self.doc["conclusion"]={"terms":[mon(r(1),{"x":4})],"op":"lt","rhs":r(1)}
        actual=self.check(None,"--expect-status","ACCEPTED");self.assertEqual(actual.returncode,0,actual.stderr)
        self.assertEqual(json.loads(actual.stdout)["counts"]["domain"],2000)
        saved=self.root/"saved.json";saved.write_text(actual.stdout)
        self.assertEqual(self.check(None,"--expect-status","ACCEPTED","--compare-report",saved).stdout,actual.stdout)
        forged=json.loads(actual.stdout);forged["counts"]["applicable"]=1;saved.write_text(json.dumps(forged))
        self.rejected(self.check(None,"--expect-status","ACCEPTED","--compare-report",saved))
        self.rejected(self.check(None,"--compare-report",saved))
        self.doc["variables"][0]["max"]=r(1)
        self.rejected(self.check())

    def test_large_exact_degree_four_and_bit_guard(self):
        from fractions import Fraction
        from axiom.polynomial_check import bounded
        with self.assertRaises(ValueError):
            bounded(Fraction(1 << 4096, 1))
        with self.assertRaises(ValueError):
            bounded(Fraction(1, 1 << 4096))
        prime=999999937;den=999999929
        self.doc["variables"]=[{"name":"x","min":r(1,prime),"max":r(1,prime),"step":r(1)}]
        self.doc["assumptions"]=[]
        self.doc["conclusion"]={"terms":[mon(r(1,den),{"x":4})],"op":"eq","rhs":r(0)}
        result=self.check(None,"--expect-status","REJECTED")
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(json.loads(result.stdout)["counterexample"]["conclusion_lhs"],r(1,prime**4*den))

    def test_invalid_monomials_grids_and_literals(self):
        for setter in (
            lambda d:d["conclusion"]["terms"][0]["powers"].update(x=0),
            lambda d:d["conclusion"]["terms"][0]["powers"].update(x=2.0),
            lambda d:d["conclusion"]["terms"][0]["powers"].update(x=True),
            lambda d:d["conclusion"]["terms"][0]["powers"].update(x=5),
            lambda d:d["conclusion"]["terms"][0]["powers"].update(x=4),
            lambda d:d["conclusion"]["terms"][0]["powers"].update(z=1),
            lambda d:d["conclusion"]["terms"].append(mon(r(2),{"y":1,"x":1})),
            lambda d:d["conclusion"]["terms"][0].update(coefficient=r(0)),
            lambda d:d["conclusion"]["terms"][0].update(coefficient=r(2,4)),
            lambda d:d["conclusion"]["terms"][0].update(coefficient=r(1,-2)),
            lambda d:d["conclusion"]["terms"][0].update(coefficient=r(10**9+1)),
            lambda d:d["conclusion"].update(terms=[mon(r(1),{})]*17),
            lambda d:d.update(assumptions=d["assumptions"]*17),
            lambda d:d["variables"][0].update(step=r(1,3),max=r(1,2)),
            lambda d:d["variables"][0].update(step=r(0)),
            lambda d:d["variables"][0].update(max=r(10**9),step=r(1,10**9)),
            lambda d:d.update(unexpected=True),
        ):
            doc=copy.deepcopy(self.doc);setter(doc);self.rejected(self.check(doc))
        path=self.root/"assertion.json";path.write_bytes(b" "*(256*1024+1))
        self.rejected(cli(path,"--input-sha256",hashlib.sha256(path.read_bytes()).hexdigest()))
