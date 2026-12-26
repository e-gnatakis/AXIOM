"""Actual finite rational IR checker, with scaled-integer independent oracle."""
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
def cli(*args):
    return subprocess.run([sys.executable,"-m","axiom.rational_check",*map(str,args)],
                          capture_output=True,text=True,timeout=30)

class RationalCheckTests(unittest.TestCase):
    def setUp(self):
        work=tempfile.TemporaryDirectory();self.addCleanup(work.cleanup);self.root=Path(work.name)
        self.doc={"format":"AXIOM-FINITE-RATIONAL-ASSERTION/0.1","claim_id":"mean-grid",
                  "variables":[{"name":"x","min":r(1,10),"max":r(1,5),"step":r(1,10)},
                               {"name":"y","min":r(1,5),"max":r(3,10),"step":r(1,10)}],
                  "assumptions":[{"terms":{"x":r(1),"y":r(1)},"op":"le","rhs":r(2,5)}],
                  "conclusion":{"terms":{"x":r(1,2),"y":r(1,2)},"op":"le","rhs":r(1,5)}}

    def check(self,doc=None,*extra):
        path=self.root/"assertion.json";path.write_text(json.dumps(self.doc if doc is None else doc))
        return cli(path,"--input-sha256",hashlib.sha256(path.read_bytes()).hexdigest(),*extra)

    def rejected(self,result):
        self.assertEqual(result.returncode,2,result.stderr);self.assertEqual(result.stdout,"")
        self.assertNotIn("Traceback",result.stderr)

    def test_exact_weighted_mean_and_witness(self):
        actual=self.check(None,"--expect-status","ACCEPTED")
        self.assertEqual(actual.returncode,0,actual.stderr)
        result=json.loads(actual.stdout)
        self.assertEqual(result["counts"],{"domain":4,"applicable":3,"satisfying":3,"violating":0})
        self.assertTrue(result["formal_assertion_established"])
        self.assertFalse(result["truth_established"])
        self.doc["conclusion"]["op"]="lt"
        actual=self.check(None,"--expect-status","REJECTED")
        self.assertEqual(actual.returncode,0,actual.stderr)
        result=json.loads(actual.stdout)
        self.assertEqual(result["counts"],{"domain":4,"applicable":3,"satisfying":1,"violating":2})
        self.assertEqual(result["counterexample"],{"assignment":{"x":r(1,10),"y":r(3,10)},
                                                   "assumption_lhs":[r(2,5)],"conclusion_lhs":r(1,5)})
        self.doc["assumptions"][0]["rhs"]=r(0)
        actual=self.check(None,"--expect-status","INCONCLUSIVE")
        self.assertEqual(actual.returncode,0,actual.stderr)
        result=json.loads(actual.stdout)
        self.assertEqual(result["counts"]["applicable"],0)
        self.assertFalse(result["formal_assertion_established"])
        self.assertIsNone(result["counterexample"])

    def test_reject_invalid_rational_grid_and_inputs(self):
        for setter in (
            lambda d:d["variables"][0].update(min=r(2,20)),
            lambda d:d["variables"][0].update(min=r(1,-10)),
            lambda d:d["variables"][0].update(min=r(1,0)),
            lambda d:d["variables"][0].update(min=r(True)),
            lambda d:d["variables"][0].update(min=r(1.0,10)),
            lambda d:d["variables"][0].update(step=r(0)),
            lambda d:d["variables"][0].update(step=r(-1,10)),
            lambda d:d["variables"][0].update(max=r(1,4)),
            lambda d:d["variables"][0].update(min=r(2)),
            lambda d:d["variables"][0].update(max=r(10**9)),
            lambda d:d["variables"].append(copy.deepcopy(d["variables"][0])),
            lambda d:d["conclusion"]["terms"].update(z=r(1)),
            lambda d:d["conclusion"]["terms"].update(x=r(0)),
            lambda d:d["conclusion"].update(op="eval"),
            lambda d:d.update(unexpected=True),
        ):
            doc=copy.deepcopy(self.doc);setter(doc);self.rejected(self.check(doc))
        path=self.root/"assertion.json";path.write_text(json.dumps(self.doc))
        self.rejected(cli(path,"--input-sha256","0"*64))
        path.write_bytes(b' '*(256*1024+1))
        self.rejected(cli(path,"--input-sha256",hashlib.sha256(path.read_bytes()).hexdigest()))
        path.write_text(json.dumps(self.doc))
        path.write_text(path.read_text().replace('"claim_id":','"claim_id":"other","claim_id":'))
        self.rejected(cli(path,"--input-sha256",hashlib.sha256(path.read_bytes()).hexdigest()))

    def test_domain_limit_and_exact_replay(self):
        self.doc["variables"]=[{"name":"x","min":r(0),"max":r(9999,10000),"step":r(1,10000)}]
        self.doc["assumptions"]=[]
        self.doc["conclusion"]={"terms":{"x":r(1)},"op":"lt","rhs":r(1)}
        result=self.check(None,"--expect-status","ACCEPTED")
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(json.loads(result.stdout)["counts"]["domain"],10000)
        saved=self.root/"saved.json";saved.write_text(result.stdout)
        self.assertEqual(self.check(None,"--expect-status","ACCEPTED","--compare-report",saved).stdout,result.stdout)
        forged=json.loads(result.stdout);forged["counts"]["applicable"]=1;saved.write_text(json.dumps(forged))
        self.rejected(self.check(None,"--expect-status","ACCEPTED","--compare-report",saved))
        self.rejected(self.check(None,"--compare-report",saved))
        self.doc["variables"][0]["max"]=r(1)
        self.rejected(self.check())

    def test_independent_scaled_integer_oracle(self):
        # x grid {-2/3,-1/3,0,1/3,2/3}; y grid {-1/2,0,1/2}.
        # Scale assignments by 6 and both expressions by 36 to compare
        # exact integers independently of the checker's Fraction arithmetic.
        self.doc["variables"]=[{"name":"x","min":r(-2,3),"max":r(2,3),"step":r(1,3)},
                               {"name":"y","min":r(-1,2),"max":r(1,2),"step":r(1,2)}]
        self.doc["assumptions"]=[{"terms":{"x":r(1,2),"y":r(-1,3)},"op":"ge","rhs":r(-1,6)}]
        self.doc["conclusion"]={"terms":{"x":r(2,3),"y":r(1,2)},"op":"eq","rhs":r(0)}
        def ratio(n,d):
            g=math.gcd(n,d);return r(n//g,d//g)
        ops={"eq":lambda a,b:a==b,"ne":lambda a,b:a!=b,"lt":lambda a,b:a<b,
             "le":lambda a,b:a<=b,"gt":lambda a,b:a>b,"ge":lambda a,b:a>=b}
        for op,threshold in itertools.product(ops,(-3,6)):
            self.doc["conclusion"].update(op=op,rhs=ratio(threshold,36))
            expected={"domain":15,"applicable":0,"satisfying":0,"violating":0};first=None
            for x,y in itertools.product(range(-4,5,2),range(-3,4,3)):
                lhs_a=3*x-2*y;lhs_c=4*x+3*y
                if lhs_a < -6:continue
                expected["applicable"]+=1
                if ops[op](lhs_c,threshold):expected["satisfying"]+=1
                else:
                    expected["violating"]+=1
                    if first is None:first={"assignment":{"x":ratio(x,6),"y":ratio(y,6)},
                                           "assumption_lhs":[ratio(lhs_a,36)],"conclusion_lhs":ratio(lhs_c,36)}
            actual=self.check();self.assertEqual(actual.returncode,0,actual.stderr)
            actual=json.loads(actual.stdout)
            self.assertEqual(actual["counts"],expected)
            self.assertEqual(actual["counterexample"],first)
