"""Frozen independent compact polytope vertex oracle and strict-boundary controls."""
from fractions import Fraction
from itertools import combinations
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from axiom.exact import digest,encoded
from axiom.exact_cli import load_json
from axiom.linear_implication import ASSERTION_SCHEMA,EVIDENCE_SCHEMA,verify
from axiom.linear_synthesis import synthesize
from test_linear_implication import source,rat

CASES=[
    ("strict-boundary",["x"],[(0,1),(0,-1)],(0,1),"ACCEPTED"),
    ("open-counterexample",["x"],[(0,1),(1,-1)],(0,-1),"REJECTED"),
    ("unbounded-lower",["x"],[(-1,1)],(-2,1),"REJECTED"),
    ("unbounded-upper",["x"],[(-1,-1)],(-2,-1),"REJECTED"),
    ("zero-goal",["x"],[(0,1)],(0,0),"ACCEPTED"),
    ("contradictory",["x"],[(-1,1),(0,-1)],(0,1),"INCONCLUSIVE"),
    ("evidence-literal-bound",["x"],[(-2,Fraction(1,10**9))],(0,1),"INCONCLUSIVE"),
    ("two-dimensional",["x","y"],[(Fraction(-1,3),1,0),(Fraction(1,2),0,1)],
      (0,Fraction(3,2),Fraction(2,3)),"ACCEPTED"),
    ("unsupported-width",["a","b","c","d"],[(0,1,0,0,0)],(0,1,0,0,0),"INCONCLUSIVE"),
]

def raw_case(case):
    name,names,premises,goal,_=case
    return encoded(source(names,premises,goal,name))+b"\n"

def val(row,point):
    return row[0]+sum(c*x for c,x in zip(row[1:],point))

def exact_vertex_oracle(premises,goal):
    # Independent of elimination: every nonempty compact 2D polytope
    # (including a line or point) has a feasible vertex, and a linear
    # objective attains its minimum at one. Box constraints ensure compactness.
    vertices=[]
    for p,q in combinations(premises,2):
        c,a,b=p;d,e,f=q;det=a*f-b*e
        if not det:continue
        point=(Fraction(b*d-c*f,det),Fraction(c*e-a*d,det))
        if all(val(row,point)>=0 for row in premises):
            vertices.append(point)
    if not vertices:return "INCONCLUSIVE"
    return "REJECTED" if min(val(goal,x) for x in vertices)<0 else "ACCEPTED"

class SynthesisTests(unittest.TestCase):
    def setUp(self):
        self.schema=ASSERTION_SCHEMA.read_bytes();self.es=EVIDENCE_SCHEMA.read_bytes()

    def check(self,raw):
        result=synthesize(raw,self.schema,self.es)
        if result["status"] in ("ACCEPTED","REJECTED"):
            evidence=encoded(result["evidence"])+b"\n"
            actual=verify(raw,self.schema,evidence,self.es)
            self.assertEqual(actual["status"],result["status"])
            self.assertEqual(actual,result["verification_report"])
            self.assertEqual(result["evidence_sha256"],digest(evidence))
            self.assertTrue(actual["nonvacuity_established"])
        else:
            self.assertIsNone(result["evidence"])
            self.assertIsNone(result["verification_report"])
            self.assertFalse(result["implication_established"])
        self.assertFalse(result["solver_completeness_claimed"])
        return result

    def test_frozen_boundaries(self):
        for case in CASES:
            result=self.check(raw_case(case))
            self.assertEqual(result["status"],case[-1],case[0])
            if case[0]=="open-counterexample":
                actual=result["verification_report"]["witness"]["assignment"]["x"]
                self.assertGreater(Fraction(actual["num"],actual["den"]),0)
                self.assertLessEqual(Fraction(actual["num"],actual["den"]),1)
            if case[0]=="strict-boundary":
                self.assertEqual(result["verification_report"]["witness"]["assignment"]["x"],rat(0))

    def test_exact_compact_vertex_oracle(self):
        rng=random.Random(58271);counts={}
        for i in range(90):
            premises=[(2,1,0),(2,-1,0),(2,0,1),(2,0,-1)]
            premises += [tuple(rng.randint(-4,4) for _ in range(3)) for _ in range(2)]
            goal=tuple(rng.randint(-5,5) for _ in range(3))
            expected=exact_vertex_oracle(premises,goal)
            raw=encoded(source(["x","y"],premises,goal))
            got=self.check(raw)
            self.assertEqual(got["status"],expected,(i,premises,goal,got))
            counts[expected]=counts.get(expected,0)+1
        self.assertEqual(set(counts),{"ACCEPTED","REJECTED","INCONCLUSIVE"})

    def test_resource_controls_and_verifier_independence(self):
        raw=raw_case(CASES[0])
        with patch("axiom.linear_synthesis.MAX_ROWS",1):
            result=self.check(raw)
        self.assertEqual(result["status"],"INCONCLUSIVE")
        self.assertEqual(result["reason"],"row_limit")
        # Actual #55 verifier rejection cannot be converted into a synthetic ACCEPTED.
        with patch("axiom.linear_synthesis.verify_evidence",return_value={"status":"INCONCLUSIVE"}):
            result=synthesize(raw,self.schema,self.es)
        self.assertEqual(result["status"],"INCONCLUSIVE")
        self.assertIsNone(result["evidence"])

    def test_actual_cli_generated_evidence(self):
        examples=Path(__file__).resolve().parents[1]/"examples/linear-synthesis"
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp)
            for case in CASES:
                name=case[0];p=examples/(name+".json");raw=raw_case(case);self.assertEqual(p.read_bytes(),raw)
                args=[str(p),"--input-sha256",digest(raw),"--schema-sha256",digest(self.schema),
                      "--evidence-schema-sha256",digest(self.es),"--expect-status",case[-1]]
                path=directory/(name+".evidence.json")
                cmd=[sys.executable,"-m","axiom.linear_synthesis",*args,"--evidence-output",str(path)]
                got=subprocess.run(cmd,capture_output=True,check=True)
                result=load_json(got.stdout)
                self.assertEqual(result["status"],case[-1])
                if case[-1]=="INCONCLUSIVE":
                    self.assertFalse(path.exists())
                    continue
                self.assertEqual(digest(path.read_bytes()),result["evidence_sha256"])
                replay=subprocess.run([sys.executable,"-m","axiom.linear_implication",*args,
                                       "--evidence",str(path),"--evidence-sha256",digest(path.read_bytes())],
                                      capture_output=True,check=True)
                self.assertEqual(load_json(replay.stdout),result["verification_report"])
                before=path.read_bytes()
                duplicate=subprocess.run(cmd,capture_output=True)
                self.assertEqual(duplicate.returncode,2)
                self.assertFalse(duplicate.stdout)
                self.assertEqual(path.read_bytes(),before)

    def test_actual_default_row_cap_and_report_replay(self):
        examples=Path(__file__).resolve().parents[1]/"examples/linear-synthesis"
        raw=(examples/"row-cap.json").read_bytes()
        result=self.check(raw)
        self.assertEqual(result["status"],"INCONCLUSIVE")
        self.assertEqual(result["reason"],"row_limit")
        self.assertLessEqual(result["peak_projected_rows"],128)
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp);report=directory/"report.json"
            p=examples/"two-dimensional.json"
            args=[sys.executable,"-m","axiom.linear_synthesis",str(p),
                "--input-sha256",digest(p.read_bytes()),"--schema-sha256",digest(self.schema),
                "--evidence-schema-sha256",digest(self.es),"--expect-status","ACCEPTED"]
            got=subprocess.run(args,capture_output=True,check=True)
            report.write_bytes(got.stdout)
            replay=subprocess.run(args+["--compare-report",str(report),"--report-sha256",digest(got.stdout)],
                                  capture_output=True,check=True)
            self.assertEqual(replay.stdout,got.stdout)
            forged=load_json(got.stdout);forged["evidence"]["weights"][0]=rat(-1)
            forged["evidence_sha256"]=digest(encoded(forged["evidence"])+b"\n")
            report.write_bytes(encoded(forged)+b"\n")
            output=directory/"forged-evidence.json"
            failure=subprocess.run(args+["--compare-report",str(report),"--report-sha256",digest(report.read_bytes()),
                                         "--evidence-output",str(output)],capture_output=True)
            self.assertEqual(failure.returncode,2)
            self.assertFalse(failure.stdout)
            self.assertFalse(output.exists())
            self.assertFalse(list(directory.glob(".axiom-evidence-*")))

    def test_atomic_publish_controls(self):
        from axiom.linear_synthesis import publish_evidence
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp);out=directory/"out"
            with patch("axiom.linear_synthesis.os.fsync",side_effect=OSError("interrupted write")):
                with self.assertRaises(OSError):
                    publish_evidence(out,b"complete evidence")
            self.assertFalse(out.exists())
            self.assertFalse(list(directory.glob(".axiom-evidence-*")))
            target=directory/"target";target.write_bytes(b"untouched")
            out.symlink_to(target)
            with self.assertRaises(FileExistsError):
                publish_evidence(out,b"complete evidence")
            self.assertEqual(target.read_bytes(),b"untouched")
            self.assertFalse(list(directory.glob(".axiom-evidence-*")))
