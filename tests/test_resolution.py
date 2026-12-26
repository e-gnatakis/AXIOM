"""Frozen independent exhaustive Boolean truth-table and proof closure oracle."""
from copy import deepcopy
from itertools import product
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from jsonschema import ValidationError

from axiom.exact import digest,encoded
from axiom.exact_cli import load_json
from axiom.resolution import verify,ASSERTION_SCHEMA,EVIDENCE_SCHEMA

DOMAIN="total_boolean_assignments"
def source(names,clauses,claim="oracle"):
    return {"format":"AXIOM-CNF-UNSAT/0.1","claim_id":claim,"domain":DOMAIN,"variables":names,
            "clauses":[{"id":"c"+str(i),"literals":sorted(lits)} for i,lits in enumerate(clauses)]}

def proof(raw,steps,conclusion):
    return {"format":"AXIOM-CNF-UNSAT-EVIDENCE/0.1","assertion_sha256":digest(raw),
            "kind":"resolution_proof","steps":steps,"conclusion":conclusion}

def assignment(raw,names,values):
    return {"format":"AXIOM-CNF-UNSAT-EVIDENCE/0.1","assertion_sha256":digest(raw),
            "kind":"satisfying_assignment","assignment":dict(zip(names,values))}

def step(id,left,right,pivot,resolvent):
    return {"id":id,"left":left,"right":right,"pivot":pivot,"resolvent":sorted(resolvent)}

# Frozen before checker implementation. Literal positive means variable true.
CASES=[
 ("unit-contradiction",["x"],[[1],[-1]],[step("r0","c0","c1","x",[])],"r0",None,"ACCEPTED"),
 ("distributed-contradiction",["x","y"],[[1,2],[-1,2],[1,-2],[-1,-2]],
   [step("r0","c0","c1","x",[2]),step("r1","c2","c3","x",[-2]),step("r2","r0","r1","y",[])],"r2",None,"ACCEPTED"),
 ("satisfiable",["x","y"],[[1,2],[-1]],None,None,[False,True],"REJECTED"),
 ("empty-cnf",["x"],[],None,None,[False],"REJECTED"),
 ("empty-clause",["x"],[[]],[],"c0",None,"ACCEPTED"),
 ("tautology",["x"],[[-1,1]],None,None,[False],"REJECTED"),
 ("tautological-resolution",["x"],[[-1,1],[1],[-1]],
   [step("r0","c0","c2","x",[-1]),step("r1","c1","r0","x",[])],"r1",None,"ACCEPTED"),
 ("forward-reference",["x"],[[1],[-1]],[step("r0","r1","c1","x",[]),step("r1","c0","c1","x",[])],"r0",None,"INCONCLUSIVE"),
 ("wrong-orientation",["x"],[[1],[-1]],[step("r0","c1","c0","x",[])],"r0",None,"INCONCLUSIVE"),
 ("invented-resolvent",["x","y"],[[1,2],[-1]],[step("r0","c0","c1","x",[])],"r0",None,"INCONCLUSIVE"),
 ("nonempty-conclusion",["x"],[[1]],[],"c0",None,"INCONCLUSIVE"),
 ("false-assignment",["x"],[[1]],None,None,[False],"INCONCLUSIVE"),
 ("no-evidence",["x"],[[1],[-1]],None,None,None,"INCONCLUSIVE"),
]

def documents(case):
    name,names,clauses,steps,conclusion,values,status=case
    raw=encoded(source(names,clauses,name))+b"\n"
    ev=proof(raw,steps,conclusion) if steps is not None else assignment(raw,names,values) if values is not None else None
    return raw,encoded(ev)+b"\n" if ev is not None else None,status

def truth(names,clauses):
    # Independent exhaustive direct Boolean semantics; empty CNF true,
    # an empty clause false. No resolution operations here.
    for values in product((False,True),repeat=len(names)):
        if all(any(values[abs(lit)-1] == (lit>0) for lit in clause) for clause in clauses):
            return values
    return None

def closure_proof(raw,names,clauses):
    # Test-only proof construction independent of verifier. Every actual UNSAT
    # classification comes from truth table, not proof search outcome.
    known={frozenset(c):"c"+str(i) for i,c in enumerate(clauses)}
    steps=[]
    while frozenset() not in known:
        added=False
        for left in list(known):
            for right in list(known):
                for i,name in enumerate(names,1):
                    if i not in left or -i not in right:continue
                    resolvent=(left-{i})|(right-{-i})
                    if resolvent not in known:
                        name_id="r"+str(len(steps))
                        steps.append(step(name_id,known[left],known[right],name,resolvent))
                        known[resolvent]=name_id;added=True
                        if not resolvent:return proof(raw,steps,name_id)
        if not added:raise AssertionError("independent test closure failed for truth-table UNSAT case")
    return proof(raw,steps,known[frozenset()])

class ResolutionTests(unittest.TestCase):
    def setUp(self):
        self.schema=ASSERTION_SCHEMA.read_bytes();self.es=EVIDENCE_SCHEMA.read_bytes()

    def check(self,raw,blob):
        return verify(raw,self.schema,blob,self.es)

    def test_frozen_examples(self):
        for case in CASES:
            raw,blob,status=documents(case)
            result=self.check(raw,blob)
            self.assertEqual(result["status"],status,case[0])
            self.assertEqual(result["unsatisfiability_established"],status=="ACCEPTED")
            self.assertEqual(result["satisfiability_established"],status=="REJECTED")
            self.assertFalse(result["solver_completeness_claimed"])
            if status=="INCONCLUSIVE":
                self.assertIsNone(result["verified_proof"])
                self.assertIsNone(result["satisfying_assignment"])

    def test_exhaustive_two_variable_cnf_truth_tables(self):
        names=["x","y"]
        clauses=[tuple(sorted((i+1)*v for i,v in enumerate(signs) if v))
                 for signs in product((-1,0,1),repeat=2)]
        counts={}
        for mask in range(1<<len(clauses)):
            selected=[c for i,c in enumerate(clauses) if mask&(1<<i)]
            expected_assignment=truth(names,selected)
            raw=encoded(source(names,selected))
            if expected_assignment is None:
                ev=closure_proof(raw,names,selected);expected="ACCEPTED"
            else:
                ev=assignment(raw,names,expected_assignment);expected="REJECTED"
            result=self.check(raw,encoded(ev))
            self.assertEqual(result["status"],expected,mask)
            counts[expected]=counts.get(expected,0)+1
        self.assertEqual(sum(counts.values()),512)
        self.assertEqual(set(counts),{"ACCEPTED","REJECTED"})

    def test_malformed_and_failed_evidence(self):
        raw,blob,_=documents(CASES[0]);doc=load_json(raw);ev=load_json(blob)
        for value in (True,0,2,1.0):
            bad=deepcopy(doc);bad["clauses"][0]["literals"]=[value]
            with self.assertRaises((ValueError,TypeError,ValidationError)):
                self.check(encoded(bad),None)
        for lits in ([1,-1],[-1,-1]):
            bad=deepcopy(doc);bad["clauses"][0]["literals"]=lits
            with self.assertRaises((ValueError,TypeError,ValidationError)):
                self.check(encoded(bad),None)
        for key,value in (("domain","real_points"),("variables",["x","x"])):
            bad=deepcopy(doc);bad[key]=value
            with self.assertRaises((ValueError,TypeError,ValidationError)):
                self.check(encoded(bad),None)
        bad=deepcopy(doc);bad["clauses"][1]["id"]="c0"
        with self.assertRaises(ValueError):self.check(encoded(bad),None)
        for key,value in (("id","c0"),("pivot","unknown"),("resolvent",[True]),("resolvent",[2])):
            bad=deepcopy(ev);bad["steps"][0][key]=value
            with self.assertRaises((ValueError,TypeError,ValidationError)):
                self.check(raw,encoded(bad))
        for key,value in (("left","missing"),("left","r0"),("right","c0"),("resolvent",[1])):
            bad=deepcopy(ev);bad["steps"][0][key]=value
            self.assertEqual(self.check(raw,encoded(bad))["status"],"INCONCLUSIVE")
        bad=deepcopy(ev);bad["assertion_sha256"]="0"*64
        with self.assertRaises(ValueError):self.check(raw,encoded(bad))
        for values in ({"x":0},{"x":"false"},{},{"x":False,"z":True}):
            bad=assignment(raw,["x"],[False]);bad["assignment"]=values
            with self.assertRaises((ValueError,TypeError,ValidationError)):
                self.check(raw,encoded(bad))

    def test_actual_operation_cap_no_partial_proof(self):
        names=["x"+str(i) for i in range(1,33)]
        clause=list(range(-32,0))+list(range(1,33))
        raw=encoded(source(names,[clause,clause,[]],"resource-control"))
        # Each step really is the full wide tautological resolvent. No early
        # empty source shortcut may accept if supplied evidence was incomplete.
        steps=[step("r"+str(i),"c0","c1","x1",clause) for i in range(512)]
        ev=encoded(proof(raw,steps,"c2"))
        result=self.check(raw,ev)
        self.assertEqual(result["status"],"INCONCLUSIVE")
        self.assertEqual(result["reason"],"literal_operation_limit")
        self.assertIsNone(result["verified_proof"])

    def test_random_three_variable_truth_tables_including_tautologies(self):
        import random
        rng=random.Random(92173);names=["x","y","z"];counts={}
        for i in range(100):
            clauses=[]
            for _ in range(rng.randint(0,10)):
                # Both polarities may occur in a clause; empty clause and
                # empty CNF are also independently evaluated.
                pool=[-3,-2,-1,1,2,3]
                clauses.append(sorted(rng.sample(pool,rng.randint(0,6))))
            point=truth(names,clauses)
            raw=encoded(source(names,clauses))
            ev=closure_proof(raw,names,clauses) if point is None else assignment(raw,names,point)
            expected="ACCEPTED" if point is None else "REJECTED"
            result=self.check(raw,encoded(ev));self.assertEqual(result["status"],expected,i)
            counts[expected]=counts.get(expected,0)+1
        self.assertEqual(sum(counts.values()),100)
        self.assertEqual(set(counts),{"ACCEPTED","REJECTED"})

    def test_actual_cli_raw_replay_and_coordinated_forgery(self):
        examples=Path(__file__).resolve().parents[1]/"examples/resolution"
        with tempfile.TemporaryDirectory() as tmp:
            report=Path(tmp)/"report.json"
            for case in CASES:
                name=case[0];raw,blob,status=documents(case)
                p=examples/(name+".json");self.assertEqual(p.read_bytes(),raw)
                cmd=[sys.executable,"-m","axiom.resolution",str(p),
                     "--input-sha256",digest(raw),"--schema-sha256",digest(self.schema),
                     "--evidence-schema-sha256",digest(self.es),"--expect-status",status]
                if blob is not None:
                    e=p.with_name(name+".evidence.json");self.assertEqual(e.read_bytes(),blob)
                    cmd+=["--evidence",str(e),"--evidence-sha256",digest(blob)]
                got=subprocess.run(cmd,capture_output=True,check=True)
                actual=load_json(got.stdout);self.assertEqual(actual["status"],status)
                report.write_bytes(got.stdout)
                replay=subprocess.run(cmd+["--compare-report",str(report),"--report-sha256",digest(got.stdout)],
                                      capture_output=True,check=True)
                self.assertEqual(replay.stdout,got.stdout)
                actual["status"]="ACCEPTED" if status!="ACCEPTED" else "REJECTED"
                actual["unsatisfiability_established"]=not actual["unsatisfiability_established"]
                report.write_bytes(encoded(actual)+b"\n")
                broken=subprocess.run(cmd+["--compare-report",str(report),"--report-sha256",digest(report.read_bytes())],
                                      capture_output=True)
                self.assertEqual(broken.returncode,2)
                self.assertFalse(broken.stdout)
            raw,blob,_=documents(CASES[0]);ev=load_json(blob)
            ev["steps"][0]["resolvent"]=[1];e=Path(tmp)/"forged.evidence.json";e.write_bytes(encoded(ev)+b"\n")
            broken=subprocess.run([sys.executable,"-m","axiom.resolution",str(examples/"unit-contradiction.json"),
                "--input-sha256",digest(raw),"--schema-sha256",digest(self.schema),
                "--evidence",str(e),"--evidence-sha256",digest(e.read_bytes()),
                "--evidence-schema-sha256",digest(self.es),"--expect-status","ACCEPTED"],capture_output=True)
            self.assertEqual(broken.returncode,2)
            self.assertFalse(broken.stdout)

    def test_no_partial_or_malformed_trailing_proof(self):
        raw,blob,_=documents(CASES[0]);ev=load_json(blob)
        # Even a successfully derived empty clause doesn't bless subsequent
        # invalid proof evidence or malformed syntax.
        ev["steps"].append(step("r1","missing","c1","x",[]))
        result=self.check(raw,encoded(ev))
        self.assertEqual(result["status"],"INCONCLUSIVE")
        self.assertIsNone(result["verified_proof"])
        ev["steps"][-1]["resolvent"]=[True]
        with self.assertRaises((ValueError,TypeError,ValidationError)):
            self.check(raw,encoded(ev))

    def test_native_cli_actual_operation_cap(self):
        names=["x"+str(i) for i in range(1,33)];lits=list(range(-32,0))+list(range(1,33))
        raw=encoded(source(names,[lits,lits,[]],"resource-control"))+b"\n"
        evidence=encoded(proof(raw,[step("r"+str(i),"c0","c1","x1",lits) for i in range(512)],"c2"))+b"\n"
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/"source.json";ev=Path(tmp)/"evidence.json"
            src.write_bytes(raw);ev.write_bytes(evidence)
            cmd=[sys.executable,"-m","axiom.resolution",str(src),"--input-sha256",digest(raw),
                 "--schema-sha256",digest(self.schema),"--evidence",str(ev),"--evidence-sha256",digest(evidence),
                 "--evidence-schema-sha256",digest(self.es),"--expect-status"]
            result=subprocess.run(cmd+["INCONCLUSIVE"],capture_output=True,check=True)
            data=load_json(result.stdout);self.assertEqual(data["reason"],"literal_operation_limit")
            self.assertEqual(data["literal_operations"],65472)
            self.assertIsNone(data["verified_proof"])
            failed=subprocess.run(cmd+["ACCEPTED"],capture_output=True)
            self.assertEqual(failed.returncode,2)
            self.assertFalse(failed.stdout)
