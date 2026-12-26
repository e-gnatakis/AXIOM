"""Independent integer convolution oracle and real symbolic proof/negative cases."""
from collections import defaultdict
from itertools import product
import json
import random
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from axiom.exact import digest
from axiom.polynomial_identity import verify, IDENTITY_SCHEMA, MAX_INPUT

ROOT=Path(__file__).resolve().parents[1]
def v(n):return {"op":"var","name":n}
def c(n,d=1):return {"op":"const","value":{"num":n,"den":d}}
def add(*x):return {"op":"add","args":list(x)}
def mul(*x):return {"op":"mul","args":list(x)}
def power(x,n):return {"op":"pow","base":x,"exponent":n}
def doc(l,r,names=None):
    return {"format":"AXIOM-POLYNOMIAL-IDENTITY/0.1","claim_id":"oracle","variables":names or ["x","y"],"left":l,"right":r}


class IdentityTests(unittest.TestCase):
    def result(self,d):return verify(json.dumps(d).encode(),IDENTITY_SCHEMA.read_bytes())

    def test_examples_and_actual_saved_cli(self):
        for name,status in (("distributive","ACCEPTED"),("binomial","ACCEPTED"),
                            ("off-by-one","REJECTED"),("resource","INCONCLUSIVE")):
            p=ROOT/"examples/polynomial-identity"/(name+".json")
            args=[sys.executable,"-m","axiom.polynomial_identity",str(p),"--input-sha256",digest(p.read_bytes()),
                  "--schema-sha256",digest(IDENTITY_SCHEMA.read_bytes()),"--expect-status",status]
            result=subprocess.run(args,capture_output=True,timeout=30)
            self.assertEqual(result.returncode,0,result.stderr)
            report=json.loads(result.stdout);self.assertEqual(report["status"],status)
            if status=="ACCEPTED":
                self.assertEqual(report["left_terms"],report["right_terms"])
                self.assertEqual(report["difference_terms"],[])
            elif status=="REJECTED":
                self.assertEqual(report["counterexample"]["left"],{"num":8,"den":1})
                self.assertEqual(report["counterexample"]["right"],{"num":9,"den":1})
            else:
                self.assertIsNone(report["difference_terms"])
                self.assertIsNone(report["counterexample"])
            with tempfile.TemporaryDirectory() as td:
                path=Path(td)/"report.json";path.write_bytes(result.stdout)
                again=subprocess.run(args+["--compare-report",str(path),"--report-sha256",digest(path.read_bytes())],capture_output=True,timeout=30)
                self.assertEqual((again.returncode,again.stdout),(0,result.stdout))
                path.write_bytes(result.stdout+b" ")
                rejected=subprocess.run(args+["--compare-report",str(path),"--report-sha256",digest(path.read_bytes())],capture_output=True,timeout=30)
                self.assertEqual((rejected.returncode,rejected.stdout),(2,b""))

    def test_independent_integer_product_oracle(self):
        rng=random.Random(44)
        x,y=v("x"),v("y")
        powers=((1,0),(0,1),(0,0))
        for _ in range(50):
            factors=[[rng.randint(-5,5) for _ in range(3)] for _ in range(3)]
            expr=mul(*(add(mul(c(a),x),mul(c(b),y),c(k)) for a,b,k in factors))
            oracle=defaultdict(int)
            for picks in product(range(3),repeat=3):
                ex=sum(powers[i][0] for i in picks);ey=sum(powers[i][1] for i in picks)
                coeff=1
                for factor,i in zip(factors,picks):coeff*=factor[i]
                oracle[ex,ey]+=coeff
            oracle={k:v for k,v in oracle.items() if v}
            result=self.result(doc(expr,c(0)))
            actual={(t["powers"].get("x",0),t["powers"].get("y",0)):t["coefficient"]["num"] for t in result["left_terms"]}
            self.assertEqual(actual,oracle)
            self.assertEqual(result["status"],"REJECTED" if oracle else "ACCEPTED")
            if oracle:
                point=result["counterexample"]["assignment"]
                a,b=(point[n]["num"] for n in ("x","y"))
                expected=1
                for u,w,k in factors:expected*=u*a+w*b+k
                self.assertEqual(result["counterexample"]["left"],{"num":expected,"den":1})
                self.assertNotEqual(expected,0)

    def test_exact_rational_zero_and_specialization_roots(self):
        x=v("x");y=v("y")
        left=mul(c(1,3),add(x,c(-1,2)))
        right=add(mul(c(1,3),x),c(-1,6))
        self.assertEqual(self.result(doc(left,right))["status"],"ACCEPTED")
        self.assertEqual(self.result(doc(power(c(0),0),c(1)))["status"],"ACCEPTED")
        many_roots=mul(*(add(x,c(-i)) for i in range(8)))
        result=self.result(doc(mul(many_roots,y),c(0)))
        self.assertEqual(result["resource_limit"],"degree_limit")
        result=self.result(doc(many_roots,c(0)))
        self.assertEqual(result["counterexample"]["assignment"]["x"],{"num":8,"den":1})
        self.assertEqual(result["counterexample"]["left"],{"num":40320,"den":1})

    def test_resource_limits_and_invalid_nodes(self):
        huge=power(power(power(c(10**9),8),8),8)
        result=self.result(doc(huge,c(0)))
        self.assertEqual((result["status"],result["resource_limit"]),("INCONCLUSIVE","coefficient_bit_limit"))
        result=self.result(doc(power(add(v("x"),v("y"),v("z"),v("w"),c(1)),8),c(0),["x","y","z","w"]))
        self.assertEqual((result["status"],result["resource_limit"]),("INCONCLUSIVE","term_limit"))
        for bad in (c(2,2),c(1,0),c(True),v("unknown"),power(v("x"),-1),
                    power(v("x"),2.0),power({"op":"eval","code":"1"},0),{"op":"div","args":[c(1),c(2)]}):
            with self.assertRaises(ValueError):self.result(doc(bad,c(0)))
        deep=v("x")
        for _ in range(12):deep=power(deep,1)
        with self.assertRaises(ValueError):self.result(doc(deep,c(0)))
        with self.assertRaises(ValueError):self.result(doc(c(0),c(0),["x","x"]))
