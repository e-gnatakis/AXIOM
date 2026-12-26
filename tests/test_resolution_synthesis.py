"""Frozen independent exhaustive Boolean oracle for bounded proof/witness synthesis."""
from itertools import product
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from axiom.exact import digest,encoded
from axiom.exact_cli import load_json
from axiom.resolution import verify,ASSERTION_SCHEMA,EVIDENCE_SCHEMA
from axiom.resolution_synthesis import synthesize
from test_resolution import source,truth

CASES=[
    ("unit-contradiction",["x"],[[1],[-1]],"ACCEPTED"),
    ("distributed-contradiction",["x","y"],[[1,2],[-1,2],[1,-2],[-1,-2]],"ACCEPTED"),
    ("positive-and-negative-reconstruction",["x","y","z"],[[1,2],[-2],[-1,3]],"REJECTED"),
    ("negative-pivot-reconstruction",["x","y"],[[-1],[1,2]],"REJECTED"),
    ("empty-cnf",["x","y"],[],"REJECTED"),
    ("empty-clause",["x"],[[]],"ACCEPTED"),
    ("tautology-only",["x","y"],[[-1,1],[-2,2]],"REJECTED"),
    ("tautology-and-contradiction",["x"],[[-1,1],[1],[-1]],"ACCEPTED"),
    ("tautological-resolvent-sat",["x","y"],[[1,2],[-1,-2]],"REJECTED"),
    ("unsupported-width",["v"+str(i) for i in range(9)],[[1],[-1]],"INCONCLUSIVE"),
    ("unsupported-count",["x"],[[1]]*25,"INCONCLUSIVE"),
]

def raw_case(case):
    name,names,clauses,status=case
    return encoded(source(names,clauses,name))+b"\n"

class ResolutionSynthesisTests(unittest.TestCase):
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
            self.assertEqual(result["verification_report_sha256"],digest(encoded(actual)+b"\n"))
        else:
            self.assertIsNone(result["evidence"]);self.assertIsNone(result["verification_report"])
            self.assertFalse(result["unsatisfiability_established"])
            self.assertFalse(result["satisfiability_established"])
        self.assertFalse(result["solver_completeness_claimed"])
        return result

    def test_frozen_examples_and_total_reconstruction(self):
        for case in CASES:
            result=self.check(raw_case(case))
            self.assertEqual(result["status"],case[-1],case[0])
            if case[0]=="positive-and-negative-reconstruction":
                self.assertEqual(result["verification_report"]["satisfying_assignment"]["assignment"],
                                 {"x":True,"y":False,"z":True})
            elif case[0]=="negative-pivot-reconstruction":
                self.assertEqual(result["verification_report"]["satisfying_assignment"]["assignment"],
                                 {"x":False,"y":True})
            elif case[0]=="empty-cnf":
                self.assertEqual(result["verification_report"]["satisfying_assignment"]["assignment"],{"x":False,"y":False})
            elif case[0]=="empty-clause":
                self.assertEqual(result["verification_report"]["verified_proof"]["steps_checked"],0)

    def test_exhaustive_truth_table_oracle(self):
        names=["x","y"]
        clauses=[tuple(sorted((i+1)*v for i,v in enumerate(signs) if v))
                 for signs in product((-1,0,1),repeat=2)]
        counts={}
        for mask in range(1<<len(clauses)):
            selected=[c for i,c in enumerate(clauses) if mask&(1<<i)]
            expected="ACCEPTED" if truth(names,selected) is None else "REJECTED"
            result=self.check(encoded(source(names,selected)))
            self.assertEqual(result["status"],expected,mask)
            counts[expected]=counts.get(expected,0)+1
        self.assertEqual(counts,{"ACCEPTED":417,"REJECTED":95})

    def test_random_three_four_variable_oracle(self):
        rng=random.Random(38104);counts={}
        for i in range(120):
            names=list("xyzw"[:3+i%2])
            pool=[*range(-len(names),0),*range(1,len(names)+1)]
            clauses=[sorted(rng.sample(pool,rng.randint(1,min(4,len(pool))))) for _ in range(rng.randint(0,14))]
            expected="ACCEPTED" if truth(names,clauses) is None else "REJECTED"
            result=self.check(encoded(source(names,clauses)))
            self.assertEqual(result["status"],expected,(i,clauses,result))
            counts[expected]=counts.get(expected,0)+1
        self.assertEqual(sum(counts.values()),120)
        self.assertEqual(set(counts),{"ACCEPTED","REJECTED"})

    def test_preallocation_caps_and_separate_verifier(self):
        raw=raw_case(CASES[1])
        for name,value,reason in (("MAX_PAIRS",1,"pair_limit"),("MAX_ACTIVE",1,"active_clause_limit"),
                                  ("MAX_DERIVED_STEPS",0,"derived_step_limit"),("MAX_LITERAL_OPERATIONS",1,"literal_operation_limit")):
            with patch("axiom.resolution_synthesis."+name,value):
                result=self.check(raw)
            self.assertEqual(result["status"],"INCONCLUSIVE")
            self.assertEqual(result["reason"],reason)
        with patch("axiom.resolution_synthesis.verify_evidence",return_value={"status":"INCONCLUSIVE"}):
            result=synthesize(raw,self.schema,self.es)
        self.assertEqual(result["status"],"INCONCLUSIVE")
        self.assertIsNone(result["evidence"])

    def test_generated_id_collision(self):
        doc=source(["x"],[[1],[-1]])
        doc["clauses"][0]["id"]="dp0"
        result=self.check(encoded(doc))
        self.assertEqual(result["status"],"ACCEPTED")
        self.assertNotEqual(result["evidence"]["steps"][0]["id"],"dp0")

    def test_actual_cli_generated_evidence_replay(self):
        examples=Path(__file__).resolve().parents[1]/"examples/resolution-synthesis"
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp)
            for case in CASES:
                name=case[0];p=examples/(name+".json");raw=raw_case(case);self.assertEqual(p.read_bytes(),raw)
                args=[str(p),"--input-sha256",digest(raw),"--schema-sha256",digest(self.schema),
                      "--evidence-schema-sha256",digest(self.es),"--expect-status",case[-1]]
                path=directory/(name+".evidence.json")
                command=[sys.executable,"-m","axiom.resolution_synthesis",*args,"--evidence-output",str(path)]
                got=subprocess.run(command,capture_output=True,check=True)
                result=load_json(got.stdout)
                if case[-1]=="INCONCLUSIVE":
                    self.assertFalse(path.exists())
                    continue
                self.assertEqual(digest(path.read_bytes()),result["evidence_sha256"])
                replay=subprocess.run([sys.executable,"-m","axiom.resolution",*args,
                                       "--evidence",str(path),"--evidence-sha256",digest(path.read_bytes())],
                                      capture_output=True,check=True)
                self.assertEqual(load_json(replay.stdout),result["verification_report"])
                before=path.read_bytes()
                duplicate=subprocess.run(command,capture_output=True)
                self.assertEqual(duplicate.returncode,2)
                self.assertFalse(duplicate.stdout)
                self.assertEqual(path.read_bytes(),before)

    def test_actual_default_pair_cap_no_proof(self):
        p=Path(__file__).resolve().parents[1]/"examples/resolution-synthesis/default-cap.json"
        raw=p.read_bytes()
        doc=load_json(raw)
        # Truth-table witness is independently known, but bounded projection
        # must not emit anything from an incomplete search.
        point=truth(doc["variables"],[c["literals"] for c in doc["clauses"]])
        self.assertIsNotNone(point)
        # A separate total truth-table witness can still refute UNSAT with
        # the wider independent evidence verifier; synthesis did not find it.
        from test_resolution import assignment
        direct=verify(raw,self.schema,encoded(assignment(raw,doc["variables"],point)),self.es)
        self.assertEqual(direct["status"],"REJECTED")
        result=self.check(raw)
        self.assertEqual(result["status"],"INCONCLUSIVE")
        self.assertEqual(result["reason"],"pair_limit")
        self.assertEqual(result["parent_pairs_examined"],421)
        self.assertEqual(result["peak_active_clauses"],37)
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"evidence.json"
            cmd=[sys.executable,"-m","axiom.resolution_synthesis",str(p),
                 "--input-sha256",digest(raw),"--schema-sha256",digest(self.schema),
                 "--evidence-schema-sha256",digest(self.es),"--expect-status","INCONCLUSIVE","--evidence-output",str(out)]
            report=subprocess.run(cmd,capture_output=True,check=True)
            self.assertEqual(load_json(report.stdout)["reason"],"pair_limit")
            self.assertFalse(out.exists())

    def test_preserve_exact_replay_and_reject_repinned_forgery(self):
        p=Path(__file__).resolve().parents[1]/"examples/resolution-synthesis/distributed-contradiction.json"
        raw=p.read_bytes()
        cmd=[sys.executable,"-m","axiom.resolution_synthesis",str(p),"--input-sha256",digest(raw),
             "--schema-sha256",digest(self.schema),"--evidence-schema-sha256",digest(self.es),"--expect-status","ACCEPTED"]
        got=subprocess.run(cmd,capture_output=True,check=True)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"report.json";path.write_bytes(got.stdout)
            replay=subprocess.run(cmd+["--compare-report",str(path),"--report-sha256",digest(got.stdout)],capture_output=True,check=True)
            self.assertEqual(replay.stdout,got.stdout)
            forged=load_json(got.stdout);forged["evidence"]["steps"][0]["resolvent"]=[]
            forged["evidence_sha256"]=digest(encoded(forged["evidence"])+b"\n")
            path.write_bytes(encoded(forged)+b"\n")
            out=Path(tmp)/"evidence.json"
            failure=subprocess.run(cmd+["--compare-report",str(path),"--report-sha256",digest(path.read_bytes()),
                                       "--evidence-output",str(out)],capture_output=True)
            self.assertEqual(failure.returncode,2)
            self.assertFalse(failure.stdout)
            self.assertFalse(out.exists())
