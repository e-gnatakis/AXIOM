"""Exact conversion/coverage oracle, real outcomes and fail-closed interval pins."""
from fractions import Fraction
import json
from math import comb
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

from axiom.bernstein_interval import verify,INTERVAL_SCHEMA,FORMAT
from axiom.exact import digest

ROOT=Path(__file__).resolve().parents[1]
def wire(q):return {"num":q.numerator,"den":q.denominator}
def q(v):return Fraction(v["num"],v["den"])
def c(n,d=1):return {"op":"const","value":{"num":n,"den":d}}
def v():return {"op":"var","name":"x"}
def power(x,n):return {"op":"pow","base":x,"exponent":n}
def add(*x):return {"op":"add","args":list(x)}
def mul(*x):return {"op":"mul","args":list(x)}
def doc(expr,a,b):
    return {"format":FORMAT,"claim_id":"oracle","variable":"x","interval":{"lower":wire(a),"upper":wire(b)},"polynomial":expr}


class BernsteinTests(unittest.TestCase):
    def result(self,d):return verify(json.dumps(d).encode(),INTERVAL_SCHEMA.read_bytes())

    def test_examples_live_cli_and_saved_replay(self):
        for name,status in (("square","ACCEPTED"),("negative","REJECTED"),("unresolved","INCONCLUSIVE")):
            p=ROOT/"examples/polynomial-nonnegativity"/(name+".json")
            args=[sys.executable,"-m","axiom.bernstein_interval",str(p),"--input-sha256",digest(p.read_bytes()),
                  "--schema-sha256",digest(INTERVAL_SCHEMA.read_bytes()),"--expect-status",status]
            result=subprocess.run(args,capture_output=True,timeout=30)
            self.assertEqual(result.returncode,0,result.stderr)
            actual=json.loads(result.stdout);self.assertEqual(actual["status"],status)
            if name=="square":
                self.assertEqual(list(map(q,actual["root_bernstein_coefficients"])),[1,-1,1])
                self.assertEqual([(q(l["lower"]),q(l["upper"])) for l in actual["leaves"]],[(-1,0),(0,1)])
                self.assertTrue(actual["nonnegativity_established"])
            elif name=="negative":
                self.assertEqual(q(actual["counterexample"]["assignment"]["x"]),0)
                self.assertEqual(q(actual["counterexample"]["value"]),Fraction(-1,4))
                self.assertFalse(actual["coverage_complete"])
            else:
                self.assertFalse(actual["nonnegativity_established"])
                self.assertTrue(actual["coverage_complete"])
                self.assertEqual(sum(l["status"]=="UNRESOLVED" for l in actual["leaves"]),1)
                self.assertIsNone(actual["counterexample"])
            with tempfile.TemporaryDirectory() as td:
                path=Path(td)/"report.json";path.write_bytes(result.stdout)
                r=subprocess.run(args+["--compare-report",str(path),"--report-sha256",digest(path.read_bytes())],capture_output=True,timeout=30)
                self.assertEqual((r.returncode,r.stdout),(0,result.stdout))
                actual["nonnegativity_established"]=not actual["nonnegativity_established"];path.write_text(json.dumps(actual))
                bad=subprocess.run(args+["--compare-report",str(path),"--report-sha256",digest(path.read_bytes())],capture_output=True,timeout=30)
                self.assertEqual((bad.returncode,bad.stdout),(2,b""))

    def test_independent_exact_polynomial_basis_oracle_and_cover(self):
        rng=random.Random(137)
        for _ in range(60):
            coeff=[Fraction(rng.randrange(-7,8),rng.randrange(1,6)) for _ in range(rng.randrange(2,7))]
            expression=add(*(mul(c(t.numerator,t.denominator),power(v(),i)) for i,t in enumerate(coeff)))
            a=Fraction(rng.randrange(-8,0),rng.randrange(1,5));b=Fraction(rng.randrange(1,8),rng.randrange(1,5))
            result=self.result(doc(expression,a,b))
            self.assertIsNotNone(result["root_bernstein_coefficients"])
            def original(x):return sum(t*x**i for i,t in enumerate(coeff))
            def check_coeffs(values,lo,hi):
                n=len(values)-1
                # n+1 exact distinct evaluations establish equality for
                # degree <= n polynomials; independent basis formula here.
                for k in range(n+1):
                    t=Fraction(k,n or 1)
                    expected=sum(q(value)*comb(n,i)*t**i*(1-t)**(n-i) for i,value in enumerate(values))
                    self.assertEqual(expected,original(lo+(hi-lo)*t))
            check_coeffs(result["root_bernstein_coefficients"],a,b)
            if result["counterexample"]:
                x=q(result["counterexample"]["assignment"]["x"])
                self.assertTrue(a<=x<=b);self.assertLess(original(x),0)
                self.assertEqual(q(result["counterexample"]["value"]),original(x))
            else:
                cur=a
                for leaf in result["leaves"]:
                    lo,hi=q(leaf["lower"]),q(leaf["upper"]);self.assertEqual(lo,cur);self.assertLess(lo,hi);cur=hi
                    check_coeffs(leaf["coefficients"],lo,hi)
                    if leaf["status"]=="BERNSTEIN_NONNEGATIVE":self.assertTrue(all(q(v)>=0 for v in leaf["coefficients"]))
                self.assertEqual(cur,b)
                self.assertEqual(result["status"]=="ACCEPTED",all(l["status"]=="BERNSTEIN_NONNEGATIVE" for l in result["leaves"]))

    def test_rational_endpoint_and_resource_or_malformed(self):
        actual=self.result(doc(add(v(),c(-1)),Fraction(1,3),Fraction(3,2)))
        self.assertEqual(actual["status"],"REJECTED")
        self.assertEqual(q(actual["counterexample"]["assignment"]["x"]),Fraction(1,3))
        self.assertEqual(q(actual["counterexample"]["value"]),Fraction(-2,3))
        result=self.result(doc(mul(power(v(),8),v()),Fraction(0),Fraction(1)))
        self.assertEqual(result["resource_limit"],"degree_limit")
        self.assertIsNone(result["root_bernstein_coefficients"])
        for bad in (doc(v(),Fraction(1),Fraction(1)),doc(v(),Fraction(1),Fraction(0)),
                    doc({"op":"eval"},Fraction(0),Fraction(1)),
                    doc({"op":"var","name":"y"},Fraction(0),Fraction(1)),
                    doc(power(v(),-1),Fraction(0),Fraction(1))):
            with self.assertRaises(ValueError):self.result(bad)
        for value in ({"num":2,"den":2},{"num":1,"den":0},{"num":1.0,"den":1}):
            d=doc(v(),Fraction(0),Fraction(1));d["interval"]["lower"]=value
            with self.assertRaises(ValueError):self.result(d)
