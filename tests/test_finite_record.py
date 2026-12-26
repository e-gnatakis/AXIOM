"""Portable finite CVR export and actual independent re-execution."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from jsonschema import Draft202012Validator
from axiom.exact import SCHEMA
from axiom.finite_check import FINITE_SCHEMA
from axiom.local_check import FINITE_RESULT_SCHEMA

ROOT = Path(__file__).resolve().parents[1]
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def cli(*args):
    return subprocess.run([sys.executable, "-m", "axiom.finite_record", *map(str,args)],
                          capture_output=True,text=True,timeout=30)

class FiniteRecordTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.work = Path(work.name)

    def options(self,status):
        assertion = ROOT / f"examples/finite-assertion/{status.lower()}.json"
        return [assertion,"--input-sha256",sha(assertion),"--schema-sha256",sha(FINITE_SCHEMA),
                "--envelope-schema-sha256",sha(FINITE_RESULT_SCHEMA),
                "--claim-id",json.loads(assertion.read_bytes())["claim_id"],"--expect-status",status,
                "--source-commit","a"*40]

    def produce(self,status):
        output=self.work/status
        result=cli("run",*self.options(status),"--output-dir",output)
        self.assertEqual(result.returncode,0,result.stderr)
        details=json.loads(result.stdout)
        self.assertEqual(details["recorded_status"],status)
        self.assertEqual(details["record_sha256"],sha(output/"record.json"))
        self.assertEqual(details["report_sha256"],sha(output/"report.json"))
        return output

    def replay(self,status,output,options=None):
        return cli("recheck",*(self.options(status) if options is None else options),
                   "--record",output/"record.json","--record-sha256",sha(output/"record.json"),
                   "--report",output/"report.json","--report-sha256",sha(output/"report.json"))

    def reject(self,result):
        self.assertEqual(result.returncode,2,result.stderr)
        self.assertEqual(result.stdout,"")
        self.assertNotIn("Traceback",result.stderr)

    def test_all_real_outcomes_export_and_replay(self):
        for status in ("ACCEPTED","REJECTED","INCONCLUSIVE"):
            output=self.produce(status)
            record=json.loads((output/"record.json").read_bytes())
            envelope=json.loads((output/"report.json").read_bytes())
            Draft202012Validator(json.loads(SCHEMA.read_bytes())).validate(record)
            self.assertEqual(record["verification"]["status"],status)
            self.assertEqual(record["verification"]["report"]["sha256"],sha(output/"report.json"))
            self.assertEqual(envelope["status"],status)
            if status=="REJECTED":
                self.assertEqual(envelope["result"]["counterexample"]["assignment"],{"x":-1,"y":1})
            before={p.name:p.read_bytes() for p in output.iterdir()}
            result=self.replay(status,output)
            self.assertEqual(result.returncode,0,result.stderr)
            check=json.loads(result.stdout)
            self.assertTrue(check["consistent"])
            self.assertTrue(check["assertion_recomputed"])
            self.assertEqual(check["recorded_status"],status)
            self.assertFalse(check["truth_established"])
            self.assertFalse(check["canonical_promotion_authorized"])
            self.assertEqual(before,{p.name:p.read_bytes() for p in output.iterdir()})

    def test_coordinated_forgery_rehash_record_and_report_fails(self):
        output=self.produce("REJECTED")
        report_path=output/"report.json";record_path=output/"record.json"
        report=json.loads(report_path.read_bytes());record=json.loads(record_path.read_bytes())
        report["result"]["counterexample"]["assignment"]["x"]=0
        report_path.write_bytes(canonical(report))
        record["verification"]["report"]["sha256"]=sha(report_path)
        del record["record_id"]
        record["record_id"]="cvr:finite:"+hashlib.sha256(canonical(record)).hexdigest()
        record_path.write_bytes(canonical(record))
        self.reject(self.replay("REJECTED",output))

    def test_record_metadata_tamper_and_time_order_fail_even_rehashed(self):
        output=self.produce("ACCEPTED")
        path=output/"record.json"
        original=json.loads(path.read_bytes())
        for setter in (lambda r:r["verification"]["backend"].update(version="9.0"),
                       lambda r:r["verification"].update(status="REJECTED"),
                       lambda r:r["verification"].update(started_at="2029-01-01T00:00:00Z"),
                       lambda r:r["claim"]["reference"].update(value="another")):
            record=json.loads(json.dumps(original));setter(record);del record["record_id"]
            record["record_id"]="cvr:finite:"+hashlib.sha256(canonical(record)).hexdigest()
            path.write_bytes(canonical(record))
            self.reject(self.replay("ACCEPTED",output))

    def test_independent_inputs_and_output_directory(self):
        output=self.produce("ACCEPTED")
        for flag in ("--input-sha256","--schema-sha256","--envelope-schema-sha256"):
            options=self.options("ACCEPTED");options[options.index(flag)+1]="0"*64
            self.reject(self.replay("ACCEPTED",output,options))
        options=self.options("ACCEPTED");options[options.index("--source-commit")+1]="b"*40
        self.reject(self.replay("ACCEPTED",output,options))
        self.reject(cli("recheck",*self.options("ACCEPTED"),"--record",output/"record.json",
                        "--record-sha256","0"*64,"--report",output/"report.json",
                        "--report-sha256",sha(output/"report.json")))
        snapshot={p.name:p.read_bytes() for p in output.iterdir()}
        self.reject(cli("run",*self.options("ACCEPTED"),"--output-dir",output))
        self.assertEqual(snapshot,{p.name:p.read_bytes() for p in output.iterdir()})
