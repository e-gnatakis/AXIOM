"""Independent exact tensor basis and prefix partition checks."""
import copy
from fractions import Fraction
from itertools import product
import json
from math import comb
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

from axiom.bernstein_box import verify,BOX_SCHEMA,FORMAT,check_cover,wire_box
from axiom.polynomial_identity import Budget
from axiom.exact import digest

ROOT=Path(__file__).resolve().parents[1]
def wire(q):return {"num":q.numerator,"den":q.denominator}
def q(v):return Fraction(v["num"],v["den"])
def c(n,d=1):return {"op":"const","value":{"num":n,"den":d}}
def v(n):return {"op":"var","name":n}
def power(x,n):return {"op":"pow","base":x,"exponent":n}
def add(*x):return {"op":"add","args":list(x)}
def mul(*x):return {"op":"mul","args":list(x)}
def doc(expr,box):
    return {"format":FORMAT,"claim_id":"oracle","variables":["x","y"],"box":wire_box(box),"polynomial":expr}


class BernsteinBoxTests(unittest.TestCase):
    def result(self,d):return verify(json.dumps(d).encode(),BOX_SCHEMA.read_bytes())

    def test_examples_live_cli_and_saved_replay(self):
        for name,status in (("sum-squares","ACCEPTED"),("negative","REJECTED"),("unresolved","INCONCLUSIVE"),("asymmetric","ACCEPTED")):
            p=ROOT/"examples/bivariate-nonnegativity"/(name+".json")
            args=[sys.executable,"-m","axiom.bernstein_box",str(p),"--input-sha256",digest(p.read_bytes()),
                  "--schema-sha256",digest(BOX_SCHEMA.read_bytes()),"--expect-status",status]
            result=subprocess.run(args,capture_output=True,timeout=30)
            self.assertEqual(result.returncode,0,result.stderr)
            actual=json.loads(result.stdout);self.assertEqual(actual["status"],status)
            if status=="ACCEPTED":
                self.assertEqual([l["path"] for l in actual["leaves"]],["00","01","10","11"])
                self.assertTrue(actual["nonnegativity_established"])
            elif status=="REJECTED":
                self.assertEqual([q(v) for v in actual["counterexample"]["assignment"].values()],[0,0])
                self.assertEqual(q(actual["counterexample"]["value"]),Fraction(-1,4))
                self.assertFalse(actual["coverage_complete"])
            else:
                self.assertFalse(actual["nonnegativity_established"])
                self.assertTrue(actual["coverage_complete"])
                self.assertEqual(len(actual["leaves"]),22)
                self.assertEqual(sum(l["status"]=="UNRESOLVED" for l in actual["leaves"]),3)
            with tempfile.TemporaryDirectory() as td:
                path=Path(td)/"report.json";path.write_bytes(result.stdout)
                r=subprocess.run(args+["--compare-report",str(path),"--report-sha256",digest(path.read_bytes())],capture_output=True,timeout=30)
                self.assertEqual((r.returncode,r.stdout),(0,result.stdout))
                actual["coverage_complete"]=not actual["coverage_complete"];path.write_text(json.dumps(actual))
                bad=subprocess.run(args+["--compare-report",str(path),"--report-sha256",digest(path.read_bytes())],capture_output=True,timeout=30)
                self.assertEqual((bad.returncode,bad.stdout),(2,b""))

    def test_independent_tensor_basis_and_cover(self):
        rng=random.Random(137)
        for _ in range(60):
            powers=[(0,0),(1,0),(0,1),(2,0),(1,1),(0,2)]
            coeff=[Fraction(rng.randrange(-7,8),rng.randrange(1,6)) for _ in powers]
            expr=add(*(mul(c(t.numerator,t.denominator),power(v("x"),i),power(v("y"),j)) for (i,j),t in zip(powers,coeff)))
            box=tuple((Fraction(rng.randrange(-8,0),rng.randrange(1,5)),Fraction(rng.randrange(1,8),rng.randrange(1,5))) for _ in range(2))
            r=self.result(doc(expr,box))
            def f(x,y):return sum(t*x**i*y**j for (i,j),t in zip(powers,coeff))
            def check_coeffs(values,coords):
                nx,ny=len(values)-1,len(values[0])-1
                (a,b),(c,d)=coords
                # Tensor degree bounds imply equality follows from an exact
                # (nx+1)×(ny+1) interpolation grid, not a sampled positivity claim.
                for k,l in product(range(nx+1),range(ny+1)):
                    t,u=Fraction(k,nx or 1),Fraction(l,ny or 1)
                    actual=sum(q(values[i][j])*comb(nx,i)*t**i*(1-t)**(nx-i)*comb(ny,j)*u**j*(1-u)**(ny-j)
                               for i,j in product(range(nx+1),range(ny+1)))
                    self.assertEqual(actual,f(a+(b-a)*t,c+(d-c)*u))
            check_coeffs(r["root_tensor_coefficients"],box)
            if r["counterexample"]:
                x,y=(q(r["counterexample"]["assignment"][n]) for n in ("x","y"))
                self.assertTrue(box[0][0]<=x<=box[0][1] and box[1][0]<=y<=box[1][1])
                self.assertEqual(q(r["counterexample"]["value"]),f(x,y));self.assertLess(f(x,y),0)
            else:
                self.assertTrue(r["coverage_complete"])
                area=Fraction(0)
                for leaf in r["leaves"]:
                    bounds=tuple((q(d["lower"]),q(d["upper"])) for d in leaf["box"])
                    check_coeffs(leaf["coefficients"],bounds)
                    self.assertTrue(all(a<=l<h<=b for (a,b),(l,h) in zip(box,bounds)))
                    area+=(bounds[0][1]-bounds[0][0])*(bounds[1][1]-bounds[1][0])
                    if leaf["status"]=="BERNSTEIN_NONNEGATIVE":self.assertTrue(all(q(v)>=0 for row in leaf["coefficients"] for v in row))
                self.assertEqual(area,(box[0][1]-box[0][0])*(box[1][1]-box[1][0]))
                self.assertEqual(r["status"]=="ACCEPTED",all(l["status"]=="BERNSTEIN_NONNEGATIVE" for l in r["leaves"]))

    def test_strict_prefix_cover_not_area_and_malformed(self):
        box=((Fraction(-1),Fraction(1)),(Fraction(-1),Fraction(1)))
        r=self.result(doc(add(power(v("x"),2),power(v("y"),2)),box))
        leaves=r["leaves"]
        for change in (lambda x:x.pop(),lambda x:x.append(copy.deepcopy(x[0])),
                       lambda x:x.reverse(),lambda x:x[0].update(path="0"),
                       lambda x:x[0]["box"][0].update(upper={"num":1,"den":2}),
                       lambda x:x[0].update(path="02"),lambda x:x[0].update(path="0"*9)):
            bad=copy.deepcopy(leaves);change(bad)
            with self.assertRaises(ValueError):check_cover(box,bad,Budget())
        for bad in (doc(v("z"),box),doc(power(v("x"),-1),box),
                    doc(v("x"),((Fraction(0),Fraction(0)),box[1])),
                    doc(v("x"),(box[0],(Fraction(2),Fraction(1))))):
            with self.assertRaises(ValueError):self.result(bad)
        d=doc(v("x"),box);d["variables"]=["x","x"]
        with self.assertRaises(ValueError):self.result(d)
        r=self.result(doc(mul(power(v("x"),8),v("y")),box))
        self.assertEqual((r["status"],r["resource_limit"]),("INCONCLUSIVE","degree_limit"))
        self.assertIsNone(r["leaves"])
