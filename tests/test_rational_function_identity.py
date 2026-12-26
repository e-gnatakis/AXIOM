"""Frozen independent integer coefficient oracle for common-domain identities."""
import json
from fractions import Fraction
from itertools import product
from pathlib import Path
import random
import unittest

from axiom.exact import encoded
from axiom.rational_function_identity import verify, FUNCTION_SCHEMA

def c(n,d=1):
    return {"op":"const","value":{"num":n,"den":d}}

def v(n):
    return {"op":"var","name":n}

def a(*nodes):
    return {"op":"add","args":list(nodes)}

def m(*nodes):
    return {"op":"mul","args":list(nodes)}

def power(node,n):
    return {"op":"pow","base":node,"exponent":n}

def assertion(names,p,q,r,s):
    return {"format":"AXIOM-RATIONAL-FUNCTION-IDENTITY/0.1","claim_id":"oracle-case",
            "variables":names,"domain":"common_rational_nonzero_denominators",
            "left":{"numerator":p,"denominator":q},"right":{"numerator":r,"denominator":s}}

def convolution(p,q):
    out={}
    for i,x in p.items():
        for j,y in q.items():
            k=tuple(a+b for a,b in zip(i,j))
            out[k]=out.get(k,0)+x*y
    return {k:x for k,x in out.items() if x}

def difference(p,q):
    out=dict(p)
    for k,x in q.items():
        out[k]=out.get(k,0)-x
    return {k:x for k,x in out.items() if x}

def expression(poly,names):
    nodes=[]
    for ex,k in sorted(poly.items()):
        factors=[c(k)]+[power(v(n),e) if e>1 else v(n) for n,e in zip(names,ex) if e]
        nodes.append(m(*factors) if len(factors)>1 else factors[0])
    return a(*nodes) if len(nodes)>1 else nodes[0] if nodes else c(0)

def evaluate(poly,point):
    from math import prod
    return sum(k*prod(v**e for e,v in zip(ex,point)) for ex,k in poly.items())

def decode(value):
    return Fraction(value["num"],value["den"])

def decoded_terms(terms,names):
    return {tuple(t["powers"].get(n,0) for n in names):decode(t["coefficient"]) for t in terms}

class FunctionTests(unittest.TestCase):
    def setUp(self):
        self.schema=FUNCTION_SCHEMA.read_bytes()

    def result(self,doc):
        return verify(encoded(doc),self.schema)

    def test_integer_oracle(self):
        rng=random.Random(31052)
        counts={}
        for i in range(60):
            names=list("xyz"[:1+i%3])
            exps=[e for e in product(range(3),repeat=len(names)) if sum(e)<=2]
            linear=[e for e in exps if sum(e)<=1]
            def sample(pool):
                return {e:k for e in rng.sample(pool,min(3,len(pool))) if (k:=rng.randint(-3,3))}
            if i%4==0:
                q,s,f=sample(linear),sample(linear),sample(linear)
                p,r=convolution(q,f),convolution(s,f)
            else:
                p,q,r,s=(sample(exps) for _ in range(4))
                if i%4==1:q={}
            d=difference(convolution(p,s),convolution(r,q))
            expected="INCONCLUSIVE" if not q or not s else "REJECTED" if d else "ACCEPTED"
            result=self.result(assertion(names,*(expression(x,names) for x in (p,q,r,s))))
            self.assertEqual(result["status"],expected,i)
            counts[expected]=counts.get(expected,0)+1
            if expected=="INCONCLUSIVE":
                self.assertIsNone(result["domain_witness"])
                self.assertFalse(result["rational_function_identity_established"])
                continue
            self.assertEqual(decoded_terms(result["cross_difference_terms"],names),d)
            self.assertEqual(decoded_terms(result["denominator_product_terms"],names),convolution(q,s))
            w=result["domain_witness"]
            point=tuple(decode(w["assignment"][n]) for n in names)
            pv,qv,rv,sv=(evaluate(x,point) for x in (p,q,r,s))
            self.assertNotEqual(qv,0);self.assertNotEqual(sv,0)
            self.assertEqual(decode(w["left_denominator"]),qv)
            self.assertEqual(decode(w["right_denominator"]),sv)
            self.assertEqual(decode(w["left_value"]),pv/qv)
            self.assertEqual(decode(w["right_value"]),rv/sv)
            self.assertEqual(pv/qv==rv/sv,expected=="ACCEPTED")
        self.assertEqual(set(counts),{"ACCEPTED","REJECTED","INCONCLUSIVE"})

    def test_semantics_and_bounds(self):
        x=v("x");y=v("y")
        cases=[
            (assertion(["x"],a(power(x,2),c(-1)),a(x,c(-1)),a(x,c(1)),c(1)),"ACCEPTED"),
            (assertion(["x"],a(power(x,2),c(-1)),a(x,c(-1)),a(x,c(2)),c(1)),"REJECTED"),
            (assertion(["x"],x,a(x,m(c(-1),x)),x,c(1)),"INCONCLUSIVE"),
            (assertion(["x","y"],x,y,m(x,y),power(y,2)),"ACCEPTED"),
            (assertion(["x"],power(x,3),c(1),power(x,3),c(1)),"INCONCLUSIVE"),
            (assertion(["x"],m(c(1,2),x),c(1,3),m(c(3,2),x),c(1)),"ACCEPTED"),
        ]
        for doc,expected in cases:
            result=self.result(doc)
            self.assertEqual(result["status"],expected)
            self.assertFalse(result["equal_defined_domains_established"])
            self.assertFalse(result["equality_at_undefined_points_established"])
            if expected=="INCONCLUSIVE":
                self.assertFalse(result["rational_function_identity_established"])
                self.assertIsNone(result["domain_witness"])

    def test_malformed(self):
        import copy
        doc=assertion(["x"],v("x"),c(1),v("x"),c(1))
        for key,value in [("domain","all_reals"),("variables",["x","x"]),("variables",["x","y","z","w"]),
                          ("left",{"numerator":v("x"),"denominator":c(1),"extra":True}),
                          ("right",{"numerator":power(v("x"),True),"denominator":c(1)}),
                          ("right",{"numerator":v("y"),"denominator":c(1)})]:
            wrong=copy.deepcopy(doc);wrong[key]=value
            with self.assertRaises((ValueError,TypeError)):
                self.result(wrong)

    def test_exact_cli_and_repinned_forgery(self):
        import subprocess
        import sys
        import tempfile
        from hashlib import sha256
        root=Path(__file__).resolve().parents[1]
        examples=root/"examples/rational-function-identity"
        statuses={"removable-pole":"ACCEPTED","off-by-one":"REJECTED","empty-domain":"INCONCLUSIVE",
                  "multivariate":"ACCEPTED","degree-limit":"INCONCLUSIVE","distinct-denominators":"REJECTED",
                  "two-excluded-points":"ACCEPTED"}
        with tempfile.TemporaryDirectory() as tmp:
            for case,status in statuses.items():
                source=examples/(case+".json")
                cmd=[sys.executable,"-m","axiom.rational_function_identity",str(source),
                     "--input-sha256",sha256(source.read_bytes()).hexdigest(),
                     "--schema-sha256",sha256(self.schema).hexdigest(),"--expect-status",status]
                got=subprocess.run(cmd,capture_output=True,check=True)
                report=Path(tmp)/"report.json";report.write_bytes(got.stdout)
                replay=subprocess.run(cmd+["--compare-report",str(report),"--report-sha256",
                                             sha256(got.stdout).hexdigest()],capture_output=True,check=True)
                self.assertEqual(got.stdout,replay.stdout)
                forged=json.loads(got.stdout)
                if forged["domain_witness"]:
                    forged["domain_witness"]["left_denominator"]={"num":0,"den":1}
                else:
                    forged["status"]="ACCEPTED"
                report.write_bytes(encoded(forged)+b"\n")
                broken=subprocess.run(cmd+["--compare-report",str(report),"--report-sha256",
                                            sha256(report.read_bytes()).hexdigest()],capture_output=True)
                self.assertEqual(broken.returncode,2)
                self.assertEqual(broken.stdout,b"")
