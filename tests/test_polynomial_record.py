"""Portable polynomial CVRs with actual replay and rehashed adversarial changes."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from jsonschema import Draft202012Validator
from axiom.exact import SCHEMA
from axiom.polynomial_check import POLYNOMIAL_SCHEMA

ROOT=Path(__file__).resolve().parents[1]
RESULT_SCHEMA=ROOT/"src/axiom/schemas/finite-polynomial-result-0.1.schema.json"
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def encoded(value):return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def cli(*args):
    return subprocess.run([sys.executable,"-m","axiom.polynomial_record",*map(str,args)],
                          capture_output=True,text=True,timeout=30)

class PolynomialRecordTests(unittest.TestCase):
    def setUp(self):
        work=tempfile.TemporaryDirectory();self.addCleanup(work.cleanup);self.work=Path(work.name)

    def options(self,status):
        path=ROOT/f"examples/polynomial-assertion/{status.lower()}.json"
        return [path,"--input-sha256",sha(path),"--schema-sha256",sha(POLYNOMIAL_SCHEMA),
                "--result-schema-sha256",sha(RESULT_SCHEMA),"--claim-id",json.loads(path.read_bytes())["claim_id"],
                "--expect-status",status,"--source-commit","a"*40]

    def produce(self,status):
        output=self.work/status;result=cli("run",*self.options(status),"--output-dir",output)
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
        self.assertEqual(result.returncode,2,result.stderr);self.assertEqual(result.stdout,"")
        self.assertNotIn("Traceback",result.stderr)

    def test_all_actual_outcomes_export_and_replay(self):
        for status in ("ACCEPTED","REJECTED","INCONCLUSIVE"):
            output=self.produce(status);before={p.name:p.read_bytes() for p in output.iterdir()}
            record=json.loads(before["record.json"]);report=json.loads(before["report.json"])
            Draft202012Validator(json.loads(SCHEMA.read_bytes())).validate(record)
            Draft202012Validator(json.loads(RESULT_SCHEMA.read_bytes())).validate(report)
            self.assertEqual(record["verification"]["status"],status)
            self.assertEqual(record["verification"]["report"]["sha256"],sha(output/"report.json"))
            self.assertEqual(report["status"],status)
            if status=="REJECTED":
                self.assertEqual(report["counterexample"]["conclusion_lhs"],{"num":1,"den":4})
            actual=self.replay(status,output);self.assertEqual(actual.returncode,0,actual.stderr)
            check=json.loads(actual.stdout)
            self.assertTrue(check["consistent"]);self.assertTrue(check["assertion_recomputed"])
            self.assertEqual(check["recorded_status"],status)
            self.assertFalse(check["truth_established"]);self.assertFalse(check["producer_authenticated"])
            self.assertFalse(check["canonical_promotion_authorized"])
            self.assertEqual(before,{p.name:p.read_bytes() for p in output.iterdir()})

    def test_coordinated_forgery_rehash_counterexample(self):
        output=self.produce("REJECTED")
        record_path=output/"record.json";report_path=output/"report.json"
        original=json.loads(report_path.read_bytes());record_orig=json.loads(record_path.read_bytes())
        for setter in (lambda d:d["counterexample"]["assignment"].update(x={"num":1,"den":3}),
                       lambda d:d["counterexample"].update(conclusion_lhs={"num":2,"den":8}),
                       lambda d:d["counts"].update(violating=2),
                       lambda d:d.update(canonical_promotion_authorized=True)):
            report=copy.deepcopy(original);record=copy.deepcopy(record_orig);setter(report)
            report_path.write_bytes(encoded(report))
            record["verification"]["report"]["sha256"]=sha(report_path);del record["record_id"]
            record["record_id"]="cvr:polynomial:"+hashlib.sha256(encoded(record)).hexdigest()
            record_path.write_bytes(encoded(record));self.reject(self.replay("REJECTED",output))
        report_path.write_bytes(b'{"broken":')
        self.reject(self.replay("REJECTED",output))

    def test_wrong_pins_claim_source_and_metadata(self):
        output=self.produce("ACCEPTED")
        for flag,value in (("--input-sha256","0"*64),("--schema-sha256","0"*64),
                           ("--result-schema-sha256","0"*64),("--claim-id","wrong"),("--source-commit","b"*40)):
            options=self.options("ACCEPTED");options[options.index(flag)+1]=value
            self.reject(self.replay("ACCEPTED",output,options))
        self.reject(cli("recheck",*self.options("ACCEPTED"),"--record",output/"record.json",
                        "--record-sha256",sha(output/"record.json"),"--report",output/"report.json",
                        "--report-sha256","0"*64))
        record_path=output/"record.json";original=json.loads(record_path.read_bytes())
        for setter in (lambda d:d["verification"].update(status="REJECTED"),
                       lambda d:d["verification"].update(started_at="2999-01-01T00:00:00Z"),
                       lambda d:d["verification"]["backend"].update(version="9.0")):
            record=copy.deepcopy(original);setter(record);del record["record_id"]
            record["record_id"]="cvr:polynomial:"+hashlib.sha256(encoded(record)).hexdigest()
            record_path.write_bytes(encoded(record));self.reject(self.replay("ACCEPTED",output))

    def test_result_witness_bit_bound_and_counts(self):
        from axiom.polynomial_record import validate_polynomial_result
        output=self.produce("REJECTED")
        report=json.loads((output/"report.json").read_bytes())
        schema=json.loads(RESULT_SCHEMA.read_bytes())
        validate_polynomial_result(report,schema)
        for setter in (lambda d:d["counterexample"].update(conclusion_lhs={"num":1<<4096,"den":1}),
                       lambda d:d["counterexample"].update(conclusion_lhs={"num":1,"den":1<<4096}),
                       lambda d:d["counts"].update(domain=2001),
                       lambda d:d["counterexample"].update(conclusion_lhs={"num":2,"den":8})):
            changed=copy.deepcopy(report);setter(changed)
            from jsonschema import ValidationError
            with self.assertRaises((ValueError,ValidationError)):
                validate_polynomial_result(changed,schema)

    def test_unreduced_grid_and_oversize_assertion_fail_without_output(self):
        input_path=self.work/"assertion.json";doc=json.loads((ROOT/"examples/polynomial-assertion/accepted.json").read_bytes())
        options=self.options("ACCEPTED");options[0]=input_path
        for data in (json.dumps({**doc,"variables":[{"name":"x","min":{"num":0,"den":1},"max":{"num":2000,"den":1},"step":{"num":1,"den":1}}]}).encode(),
                     b" "*(256*1024+1)):
            input_path.write_bytes(data);options[options.index("--input-sha256")+1]=sha(input_path)
            out=self.work/"bad"
            self.reject(cli("run",*options,"--output-dir",out));self.assertFalse(out.exists())
        output=self.produce("ACCEPTED");before={p.name:p.read_bytes() for p in output.iterdir()}
        self.reject(cli("run",*self.options("ACCEPTED"),"--output-dir",output))
        self.assertEqual(before,{p.name:p.read_bytes() for p in output.iterdir()})
