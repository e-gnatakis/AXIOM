"""Actual polynomial CVR replay in mixed, versioned finite plans."""
import copy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from jsonschema import ValidationError
from axiom.local_check import validate_result_envelope

ROOT=Path(__file__).resolve().parents[1]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def encoded(value):return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def cli(module,*args):
    return subprocess.run([sys.executable,"-m",module,*map(str,args)],
                          capture_output=True,text=True,timeout=30)

class PolynomialRecordPlanTests(unittest.TestCase):
    def setUp(self):
        work=tempfile.TemporaryDirectory();self.addCleanup(work.cleanup);self.work=Path(work.name)
        self.root=shutil.copytree(ROOT/"examples",self.work/"examples")
        self.plan=json.loads((self.root/"check-plan/polynomial-record-plan-v05.json").read_bytes())

    def plan_run(self,plan=None,*extra):
        path=self.work/"plan.json";path.write_text(json.dumps(self.plan if plan is None else plan))
        return cli("axiom.verification_plan",path,"--root",self.root,"--plan-sha256",sha(path),*extra)

    def rejected(self,result):
        self.assertEqual(result.returncode,2,result.stderr);self.assertEqual(result.stdout,"")
        self.assertNotIn("Traceback",result.stderr)

    def direct(self,step,*extra):
        return cli("axiom.local_check","replay-polynomial-record",self.root/step["artifact"]["path"],
                   "--input-sha256",step["artifact"]["sha256"],"--schema-sha256",step["schema_sha256"],
                   "--result-schema-sha256",step["result_schema_sha256"],"--claim-id",step["claim_id"],
                   "--claim-kind",step["claim_kind"],"--expect-status",step["expected_status"],
                   "--source-commit",step["source_commit"],"--record",self.root/step["record"]["path"],
                   "--record-sha256",step["record"]["sha256"],"--report",self.root/step["report"]["path"],
                   "--report-sha256",step["report"]["sha256"],*extra)

    def test_real_mixed_archive_plan_and_saved_replay(self):
        result=self.plan_run();self.assertEqual(result.returncode,0,result.stderr)
        report=json.loads(result.stdout);self.assertEqual(report["format"],"AXIOM-CHECK-PLAN-RESULT/0.5")
        envelopes=[entry["envelope"] for entry in report["steps"]]
        self.assertEqual([x["status"] for x in envelopes],["VALIDATED"]+["CONSISTENT"]*7)
        self.assertEqual([x["format"] for x in envelopes],
                         ["AXIOM-LOCAL-CHECK/0.1"]*2+["AXIOM-LOCAL-CHECK/0.3"]+["AXIOM-LOCAL-CHECK/0.4"]*2+["AXIOM-LOCAL-CHECK/0.5"]*3)
        self.assertEqual([e["result"]["recorded_status"] for e in envelopes[2:]],
                         ["REJECTED","ACCEPTED","INCONCLUSIVE","ACCEPTED","REJECTED","INCONCLUSIVE"])
        self.assertTrue(all(e["result"]["assertion_recomputed"] for e in envelopes[2:]))
        self.assertFalse(report["canonical_promotion_authorized"])
        saved=self.work/"saved.json";saved.write_text(result.stdout)
        self.assertEqual(self.plan_run(None,"--compare-report",saved).stdout,result.stdout)
        report["steps"][-1]["envelope"]["result"]["recorded_status"]="ACCEPTED"
        saved.write_text(json.dumps(report));self.rejected(self.plan_run(None,"--compare-report",saved))

    def test_direct_and_cross_invariants(self):
        step=self.plan["steps"][-2];result=self.direct(step)
        self.assertEqual(result.returncode,0,result.stderr)
        envelope=json.loads(result.stdout);validate_result_envelope(envelope)
        self.assertEqual(envelope["status"],"CONSISTENT")
        self.assertEqual(envelope["result"]["recorded_status"],"REJECTED")
        saved=self.work/"saved.json";saved.write_text(result.stdout)
        self.assertEqual(self.direct(step,"--compare-envelope",saved).stdout,result.stdout)
        for setter in (lambda r:r["result"].update(assertion_recomputed=False),
                       lambda r:r["result"].update(record_sha256="0"*64),
                       lambda r:r["result"].update(result_schema_sha256="0"*64),
                       lambda r:r["provenance"]["inputs"][0].update(extra="ignored"),
                       lambda r:r["result"].update(canonical_promotion_authorized=True),
                       lambda r:r.update(status="ACCEPTED")):
            forged=copy.deepcopy(envelope);setter(forged)
            with self.assertRaises((ValueError,ValidationError)):
                validate_result_envelope(forged)

    def test_wrong_version_claim_schema_status_artifact_and_plan_limit(self):
        for setter in (lambda p:p.update(format="AXIOM-CHECK-PLAN/0.4"),
                       lambda p:p.update(format="AXIOM-CHECK-PLAN/0.3"),
                       lambda p:p.update(format="AXIOM-CHECK-PLAN/0.2"),
                       lambda p:p.update(format="AXIOM-CHECK-PLAN/0.1"),
                       lambda p:p["steps"][-1].update(claim_id="wrong"),
                       lambda p:p["steps"][-1].update(expected_status="ACCEPTED"),
                       lambda p:p["steps"][-1].update(schema_sha256="0"*64),
                       lambda p:p["steps"][-1].update(result_schema_sha256="0"*64),
                       lambda p:p["steps"][-1]["record"].update(sha256="0"*64),
                       lambda p:p["steps"][-1]["report"].update(path="../escape.json"),
                       lambda p:p["steps"][-1].update(source_commit="0"*40),
                       lambda p:p["steps"].append({**p["steps"][0],"id":"ninth"})):
            plan=copy.deepcopy(self.plan);setter(plan);self.rejected(self.plan_run(plan))

    def test_coordinated_forgery_with_new_plan_record_report_pins(self):
        for step_id in ("polynomial-rejected","rational-accepted","archive-rejected"):
            plan=copy.deepcopy(self.plan)
            step=next(s for s in plan["steps"] if s["id"]==step_id)
            record=self.root/step["record"]["path"];report=self.root/step["report"]["path"]
            original_report,original_record=report.read_bytes(),record.read_bytes()
            result=json.loads(original_report)
            if step_id.startswith("polynomial"):
                result["counterexample"]["assignment"]["x"]={"num":1,"den":3}
                prefix="cvr:polynomial:"
            elif step_id.startswith("rational"):
                result["counts"]["satisfying"]=1
                prefix="cvr:rational:"
            else:
                result["result"]["counterexample"]["assignment"]["x"]=0
                prefix="cvr:finite:"
            report.write_bytes(encoded(result))
            cvr=json.loads(original_record);cvr["verification"]["report"]["sha256"]=sha(report)
            del cvr["record_id"]
            cvr["record_id"]=prefix+hashlib.sha256(encoded(cvr)).hexdigest()
            record.write_bytes(encoded(cvr));step["record"]["sha256"]=sha(record);step["report"]["sha256"]=sha(report)
            self.rejected(self.plan_run(plan))
            record.write_bytes(original_record);report.write_bytes(original_report)
