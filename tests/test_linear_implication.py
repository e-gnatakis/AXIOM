"""Frozen exact linear implication witnesses and independent scaled-integer oracle."""
from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

from jsonschema import ValidationError
from axiom.exact import digest, encoded
from axiom.linear_implication import verify, ASSERTION_SCHEMA, EVIDENCE_SCHEMA

def rat(x):
    x=Fraction(x)
    return {"num":x.numerator,"den":x.denominator}

def affine(names,coeffs):
    return {"relation":"ge_zero","constant":rat(coeffs[0]),"coefficients":{n:rat(x) for n,x in zip(names,coeffs[1:])}}

def source(names,premises,goal,claim="oracle"):
    return {"format":"AXIOM-LINEAR-IMPLICATION/0.1","claim_id":claim,
            "domain":"rational_assignments_satisfying_all_premises","variables":names,
            "premises":[affine(names,p) for p in premises],"conclusion":affine(names,goal)}

def evidence(raw,names,point,weights=None,slack=None):
    out={"format":"AXIOM-LINEAR-IMPLICATION-EVIDENCE/0.1","assertion_sha256":digest(raw),
         "kind":"counterexample" if weights is None else "nonnegative_combination",
         "assignment":{n:rat(x) for n,x in zip(names,point)}}
    if weights is not None:out.update(weights=[rat(x) for x in weights],slack=rat(slack))
    return out

# Independently frozen cases: each premise is (constant, coefficient(s)).
CASES=[
    ("positive",["x","y"],[(0,1,0),(0,0,1)],(0,1,2),(0,0),(1,2),0,"ACCEPTED"),
    ("rational-weights",["x","y"],[(Fraction(-1,3),1,0),(Fraction(1,2),0,1)],
      (0,Fraction(3,2),Fraction(2,3)),(Fraction(1,3),Fraction(-1,2)),(Fraction(3,2),Fraction(2,3)),Fraction(1,6),"ACCEPTED"),
    ("counterexample",["x"],[(0,1)],(-1,1),(0,),None,None,"REJECTED"),
    ("contradictory-premises",["x"],[(-1,1),(0,-1)],(-1,1),(0,),(1,0),0,"INCONCLUSIVE"),
    ("negative-weight",["x"],[(0,1)],(0,-1),(0,),(-1,),0,"INCONCLUSIVE"),
    ("incorrect-combination",["x"],[(0,1)],(-1,1),(0,),(1,),0,"INCONCLUSIVE"),
    ("invalid-counterexample",["x"],[(0,1)],(0,1),(-1,),None,None,"INCONCLUSIVE"),
    ("no-evidence",["x"],[(0,1)],(0,1),None,None,None,"INCONCLUSIVE"),
]

def documents(case):
    name,names,premises,goal,point,weights,slack,status=case
    raw=encoded(source(names,premises,goal,name))+b"\n"
    blob=encoded(evidence(raw,names,point,weights,slack))+b"\n" if point is not None else None
    return raw,blob,status

class LinearImplicationTests(unittest.TestCase):
    def setUp(self):
        self.schema=ASSERTION_SCHEMA.read_bytes()
        self.evidence_schema=EVIDENCE_SCHEMA.read_bytes()

    def check(self,raw,blob):
        return verify(raw,self.schema,blob,self.evidence_schema)

    def test_frozen_examples(self):
        for case in CASES:
            raw,blob,status=documents(case)
            result=self.check(raw,blob)
            self.assertEqual(result["status"],status,case[0])
            self.assertEqual(result["implication_established"],status=="ACCEPTED")
            self.assertEqual(result["nonvacuity_established"],status in ("ACCEPTED","REJECTED"))
            self.assertFalse(result["scientific_truth_established"])
            if status=="INCONCLUSIVE":
                self.assertIsNone(result["witness"])
                self.assertIsNone(result["combined_affine"])
            if case[0]=="rational-weights":
                self.assertEqual(result["witness"]["premise_values"],[rat(0),rat(0)])
                self.assertEqual(result["witness"]["conclusion_value"],rat(Fraction(1,6)))

    def test_independent_scaled_integer_oracle(self):
        # Premise and goal coefficients are stored as common denominator 12,
        # weights common denominator 6; thus all combined coefficients have
        # denominator 72. Compute expected conclusion from integer dot products.
        rng=random.Random(58232)
        counts={}
        for i in range(90):
            names=list("xyz"[:1+i%3]);n=len(names)
            rows=[(rng.randint(0,8),*[rng.randint(-8,8) for _ in names]) for _ in range(1+i%5)]
            weights=[rng.randint(0,8) for _ in rows]
            slack=rng.randint(0,8)
            combined=[sum(w*row[k] for w,row in zip(weights,rows))+(slack*12 if k==0 else 0)
                      for k in range(n+1)]
            if i%3==1:combined[0]-=slack*12+1000
            points=[(0,)*n][0]
            premises=[tuple(Fraction(v,12) for v in row) for row in rows]
            goal=tuple(Fraction(v,72) for v in combined)
            actual_weights=[Fraction(w,6) for w in weights]
            if i%3==0:
                expected="ACCEPTED"; mode_weights=actual_weights
            elif i%3==1:
                self.assertLess(combined[0],0);expected="REJECTED";mode_weights=None
            else:
                combined[-1]+=1;goal=tuple(Fraction(v,72) for v in combined)
                expected="INCONCLUSIVE";mode_weights=actual_weights
            raw=encoded(source(names,premises,goal))
            blob=encoded(evidence(raw,names,points,mode_weights,Fraction(slack,6)))
            result=self.check(raw,blob)
            counts[expected]=counts.get(expected,0)+1
            self.assertEqual(result["status"],expected,i)
            if expected=="ACCEPTED":
                self.assertEqual(result["combined_affine"],affine(names,goal))
            if expected in ("ACCEPTED","REJECTED"):
                self.assertEqual(result["witness"]["premise_values"],[rat(Fraction(r[0],12)) for r in rows])
                self.assertEqual(result["witness"]["conclusion_value"],rat(Fraction(combined[0],72)))
        self.assertEqual(counts,{"ACCEPTED":30,"REJECTED":30,"INCONCLUSIVE":30})

    def test_malformed_and_wrong_bindings(self):
        raw,blob,_=documents(CASES[0])
        doc=json.loads(raw);ev=json.loads(blob)
        cases=[]
        for key,value in (("domain","all_reals"),("variables",["x","x"]),("variables",["x"]*9),
                          ("premises",[])):
            bad=deepcopy(doc);bad[key]=value;cases.append(bad)
        bad=deepcopy(doc);bad["premises"][0]["relation"]="le_zero";cases.append(bad)
        bad=deepcopy(doc);bad["conclusion"]["coefficients"]["y"]={"num":2,"den":2};cases.append(bad)
        bad=deepcopy(doc);bad["conclusion"]["coefficients"].pop("x");cases.append(bad)
        bad=deepcopy(doc);bad["conclusion"]["coefficients"]["z"]=rat(1);cases.append(bad)
        bad=deepcopy(doc);bad["conclusion"]["constant"]={"num":True,"den":1};cases.append(bad)
        for bad in cases:
            altered=encoded(bad)
            with self.assertRaises((ValueError,TypeError,ValidationError)):
                self.check(altered,None)
        for key,value in (("assertion_sha256","0"*64),("kind","untrusted"),("assignment",{"x":rat(0)}),
                          ("weights",[{"num":1,"den":2},{"num":1,"den":-1}])):
            bad=deepcopy(ev);bad[key]=value
            with self.assertRaises((ValueError,TypeError,ValidationError)):
                self.check(raw,encoded(bad))
        for key,value in (("weights",[rat(1)]),("slack",rat(-1))):
            bad=deepcopy(ev);bad[key]=value
            self.assertEqual(self.check(raw,encoded(bad))["status"],"INCONCLUSIVE")

    def test_actual_cli_replay_and_coordinated_forgery(self):
        examples=Path(__file__).resolve().parents[1]/"examples/linear-implication"
        with tempfile.TemporaryDirectory() as tmp:
            report=Path(tmp)/"report.json"
            for case in CASES:
                name=case[0]
                raw,blob,status=documents(case)
                p=examples/(name+".json");self.assertEqual(p.read_bytes(),raw)
                cmd=[sys.executable,"-m","axiom.linear_implication",str(p),
                     "--input-sha256",digest(raw),"--schema-sha256",digest(self.schema),
                     "--evidence-schema-sha256",digest(self.evidence_schema),"--expect-status",status]
                if blob is not None:
                    e=p.with_name(name+".evidence.json");self.assertEqual(e.read_bytes(),blob)
                    cmd+=["--evidence",str(e),"--evidence-sha256",digest(blob)]
                got=subprocess.run(cmd,capture_output=True,check=True)
                output=json.loads(got.stdout);self.assertEqual(output["status"],status)
                report.write_bytes(got.stdout)
                replay=subprocess.run(cmd+["--compare-report",str(report),"--report-sha256",digest(got.stdout)],
                                      capture_output=True,check=True)
                self.assertEqual(replay.stdout,got.stdout)
                output["status"]="ACCEPTED" if status!="ACCEPTED" else "REJECTED"
                output["implication_established"]=not output["implication_established"]
                report.write_bytes(encoded(output)+b"\n")
                broken=subprocess.run(cmd+["--compare-report",str(report),"--report-sha256",digest(report.read_bytes())],
                                      capture_output=True)
                self.assertEqual(broken.returncode,2)
                self.assertEqual(broken.stdout,b"")
            # A repinned malicious evidence with exact claim pin, but reversed coefficient
            # or invalid nonvacuity, must not pass expected acceptance.
            raw,blob,_=documents(CASES[0])
            p=examples/"positive.json";e=Path(tmp)/"repinned-evidence.json"
            ev=json.loads(blob);ev["weights"][0]=rat(-1);e.write_bytes(encoded(ev)+b"\n")
            result=subprocess.run([sys.executable,"-m","axiom.linear_implication",str(p),
                "--input-sha256",digest(raw),"--schema-sha256",digest(self.schema),
                "--evidence",str(e),"--evidence-sha256",digest(e.read_bytes()),
                "--evidence-schema-sha256",digest(self.evidence_schema),"--expect-status","ACCEPTED"],capture_output=True)
            self.assertEqual(result.returncode,2)
            self.assertFalse(result.stdout)

    def test_nonzero_rational_points_integer_oracle(self):
        # All premise coefficients share denominator 36, points denominator 3,
        # weights denominator 6; independent direct integer sums use denominator
        # 108 for premise values and 648 for the weighted goal.
        rng=random.Random(1937)
        for i in range(40):
            names=list("xyz"[:1+i%3]);point_nums=[rng.choice([-5,-2,1,4]) for _ in names]
            rows=[];margins=[]
            for _ in range(1+i%5):
                coeffs=[3*rng.randint(-8,8) for _ in names];margin=rng.randint(0,7)
                const=margin*9-sum(k*x for k,x in zip(coeffs,point_nums))//3
                rows.append([const,*coeffs]);margins.append(margin)
            weights=[rng.randint(0,8) for _ in rows];slack=rng.randint(0,8)
            combined=[sum(w*row[k] for w,row in zip(weights,rows))+(slack*36 if k==0 else 0)
                      for k in range(len(names)+1)]
            goal_num=3*combined[0]+sum(k*x for k,x in zip(combined[1:],point_nums))
            point=[Fraction(n,3) for n in point_nums]
            premises=[[Fraction(x,36) for x in row] for row in rows]
            goal=[Fraction(x,216) for x in combined]
            expected="ACCEPTED" if i%2==0 else "REJECTED"
            if expected=="REJECTED":
                goal[0]-=Fraction(goal_num+1,648)
            raw=encoded(source(names,premises,goal))
            blob=encoded(evidence(raw,names,point,[Fraction(w,6) for w in weights] if i%2==0 else None,Fraction(slack,6)))
            result=self.check(raw,blob)
            self.assertEqual(result["status"],expected)
            self.assertEqual(result["witness"]["premise_values"],[rat(Fraction(m,4)) for m in margins])
            self.assertEqual(result["witness"]["conclusion_value"],rat(Fraction(goal_num if i%2==0 else -1,648)))
