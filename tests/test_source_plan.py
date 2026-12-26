"""Actual mapped-source plan and saved replay without external repository dependency."""
import copy
import csv
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from axiom import annual_claim, palmer_claim
from axiom.local_check import FINITE_RESULT_SCHEMA
from axiom.rational_record import RATIONAL_RESULT_SCHEMA
from axiom.source_plan import BINDING_SCHEMA, PLAN_SCHEMA_06, execute
from axiom.verification_plan import run_plan, serialized

ROOT=Path(__file__).resolve().parents[1]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


class SourcePlanTests(unittest.TestCase):
    def setUp(self):
        work=tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root=Path(work.name)
        self.plan={"format":"AXIOM-CHECK-PLAN/0.6","plan_id":"mapped-test","steps":[]}
        self.bindings={"format":"AXIOM-SOURCE-BOUND-PLAN/0.1","plan_sha256":"","bindings":[]}
        for name,module,assertion_schema,result_schema,profile,status in (
            ("annual",annual_claim,annual_claim.FINITE_SCHEMA,FINITE_RESULT_SCHEMA,"annual-co2","REJECTED"),
            ("palmer",palmer_claim,palmer_claim.RATIONAL_SCHEMA,RATIONAL_RESULT_SCHEMA,"palmer-mass","ACCEPTED")):
            if name=="annual":
                claim=json.loads((ROOT/"examples/library-plans/noaa-annual-claim-negative.json").read_bytes())
                claim.update(early={"start":2000,"end":2000},later={"start":2010,"end":2010},
                             expected_difference_millippm=10001)
                raw=b"year,mean,unc\n2000,300.00,0.10\n2010,310.00,0.10\n"
            else:
                claim=json.loads((ROOT/"examples/library-plans/palmer-claim-adelie-accepted.json").read_bytes())
                claim["expected_difference_g"]={"num":100,"den":1}
                stream=io.StringIO(newline="")
                w=csv.writer(stream,lineterminator="\n");w.writerow(palmer_claim.FIELDS)
                for i,mass,sex in ((1,4100,"MALE"),(2,4000,"FEMALE")):
                    w.writerow(["PAL0708",i,palmer_claim.SPECIES[0],"R","I","Adult, egg","id","Yes","date",
                                "NA","NA","NA",mass,sex,"NA","NA","NA"])
                raw=stream.getvalue().encode()
            source=self.root/(name+".csv");source.write_bytes(raw);claim["source_sha256"]=sha(source)
            claimpath=self.root/(name+".claim.json");claimpath.write_text(json.dumps(claim))
            assertion=self.root/(name+".assertion.json");assertion.write_bytes(module.compile_claim(claim,raw)[0])
            mode="finite" if name=="annual" else "rational";schemaflag="envelope" if mode=="finite" else "result"
            archive=self.root/(name+"-archive")
            run=subprocess.run([sys.executable,"-m","axiom."+mode+"_record","run",str(assertion),
                                "--input-sha256",sha(assertion),"--schema-sha256",sha(assertion_schema),
                                "--"+schemaflag+"-schema-sha256",sha(result_schema),"--claim-id",claim["claim_id"],
                                "--expect-status",status,"--source-commit","a"*40,"--output-dir",str(archive)],
                                capture_output=True,timeout=30)
            self.assertEqual(run.returncode,0,run.stderr)
            spec=lambda p:{"path":p.relative_to(self.root).as_posix(),"sha256":sha(p)}
            self.plan["steps"].append({"id":name,"method":"replay-"+mode+"-record","artifact":spec(assertion),
                "record":spec(archive/"record.json"),"report":spec(archive/"report.json"),"schema_sha256":sha(assertion_schema),
                schemaflag+"_schema_sha256":sha(result_schema),"claim_id":claim["claim_id"],"claim_kind":"axiom_claim",
                "source_commit":"a"*40,"expected_status":status,"requires":[] if name=="annual" else
                [{"step_id":"annual","required_status":"ACCEPTED"}]})
            self.bindings["bindings"].append({"step_id":name,"profile":profile,"claim":spec(claimpath),
                "source":spec(source),"mapping_schema_sha256":sha(module.MAPPING_SCHEMA),
                "assertion_schema_sha256":sha(assertion_schema),"assertion_sha256":sha(assertion)})

    def args(self,plan=None,bindings=None):
        p=self.root/"plan.json";p.write_text(json.dumps(self.plan if plan is None else plan))
        b=self.root/"bindings.json"
        value=copy.deepcopy(self.bindings if bindings is None else bindings);value["plan_sha256"]=sha(p)
        b.write_text(json.dumps(value))
        return SimpleNamespace(plan=p,plan_sha256=sha(p),plan_schema_sha256=sha(PLAN_SCHEMA_06),
                               bindings=b,bindings_sha256=sha(b),binding_schema_sha256=sha(BINDING_SCHEMA),
                               root=self.root,claim_root=self.root,compare_report=None,report_sha256=None)

    def test_actual_complete_and_blocked_mappings_and_replay(self):
        for required,expected in (("ACCEPTED",1),("REJECTED",0)):
            p=copy.deepcopy(self.plan);p["steps"][1]["requires"][0]["required_status"]=required
            args=self.args(p)
            raw,code=execute(args);self.assertEqual(code,expected)
            report=json.loads(raw);self.assertEqual(report["counts"],{"mapped":2,"executed":2-expected,"not_run":expected})
            actual=run_plan(args.plan,args.root,args.plan_sha256)
            self.assertEqual(report["plan_report"],actual)
            self.assertEqual(report["plan_report_sha256"],hashlib.sha256((serialized(actual)+"\n").encode()).hexdigest())
            self.assertEqual(report["mappings"][1]["mapping_status"],"MATCHES_PINNED_ASSERTION")
            self.assertEqual(report["mappings"][1]["backend_state"],"NOT_RUN" if expected else "EXECUTED")
            self.assertIsNone(report["plan_report"]["steps"][1]["envelope"]) if expected else self.assertEqual(report["mappings"][1]["backend_decision_status"],"ACCEPTED")
            saved=self.root/"saved.json";saved.write_bytes(raw);args.compare_report=saved;args.report_sha256=sha(saved)
            self.assertEqual(execute(args),(raw,code))
            report["mappings"][1]["backend_state"]="OTHER";saved.write_text(json.dumps(report));args.report_sha256=sha(saved)
            with self.assertRaisesRegex(ValueError,"saved source-bound report"):
                execute(args)

    def test_invalid_binding_and_graph_before_backend(self):
        mutations=[
            lambda b:b["bindings"].pop(),
            lambda b:b["bindings"].append(b["bindings"][0]),
            lambda b:b["bindings"][0].update(step_id="unknown"),
            lambda b:b["bindings"][0].update(profile="palmer-mass"),
            lambda b:b["bindings"][0].update(assertion_sha256="0"*64),
            lambda b:b["bindings"][0].update(assertion_schema_sha256="0"*64),
            lambda b:b["bindings"][1].update(mapping_schema_sha256="0"*64),
            lambda b:b["bindings"][1]["source"].update(path="../escape"),
            lambda b:b["bindings"][1]["claim"].update(path="../escape"),
        ]
        for change in mutations:
            b=copy.deepcopy(self.bindings);change(b)
            with patch("axiom.source_plan.run_plan",side_effect=AssertionError("backend run")):
                with self.assertRaises(ValueError):execute(self.args(bindings=b))
        plan=copy.deepcopy(self.plan);plan["steps"][0]["requires"]=[{"step_id":"palmer","required_status":"ACCEPTED"}]
        with patch("axiom.source_plan.run_plan",side_effect=AssertionError("backend run")):
            with self.assertRaisesRegex(ValueError,"cycle"):execute(self.args(plan))

    def test_blocked_source_changed_and_coordinated_repin(self):
        path=self.root/"palmer.csv";old=path.read_bytes();path.write_bytes(old.replace(b"4100",b"4101"))
        with patch("axiom.source_plan.run_plan",side_effect=AssertionError("backend run")):
            with self.assertRaisesRegex(ValueError,"independent pin"):execute(self.args())
            b=copy.deepcopy(self.bindings);entry=b["bindings"][1];entry["source"]["sha256"]=sha(path)
            claimpath=self.root/"palmer.claim.json";claim=json.loads(claimpath.read_bytes());claim["source_sha256"]=sha(path)
            claimpath.write_text(json.dumps(claim));entry["claim"]["sha256"]=sha(claimpath)
            with self.assertRaisesRegex(ValueError,"compiled source assertion"):
                execute(self.args(bindings=b))
            path.write_bytes(old.replace(b"4100",b'"bad'))
            entry["source"]["sha256"]=sha(path);claim["source_sha256"]=sha(path)
            claimpath.write_text(json.dumps(claim));entry["claim"]["sha256"]=sha(claimpath)
            with self.assertRaises(ValueError):execute(self.args(bindings=b))
