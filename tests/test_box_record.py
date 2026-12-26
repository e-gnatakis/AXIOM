"""Portable box CVRs recheck independent full-coverage certificates."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from axiom.exact import SCHEMA,digest,encoded
from axiom.box_certificate import CERT_SCHEMA
from axiom.bernstein_box import BOX_SCHEMA
from axiom.box_record import recheck

ROOT=Path(__file__).resolve().parents[1]
def pin(p):return digest(p.read_bytes())
def cli(module,*args):return subprocess.run([sys.executable,"-m",module,*map(str,args)],capture_output=True,timeout=30)

class BoxRecordTests(unittest.TestCase):
    def setUp(self):
        work=tempfile.TemporaryDirectory();self.addCleanup(work.cleanup);self.work=Path(work.name)

    def inputs(self,case,status):
        source=ROOT/"examples/bivariate-nonnegativity"/(case+".json")
        cert=self.work/(case+".certificate.json")
        options=[source,"--input-sha256",pin(source),"--schema-sha256",pin(BOX_SCHEMA),
                 "--certificate-schema-sha256",pin(CERT_SCHEMA)]
        result=cli("axiom.box_certificate","create",*options,"--expect-status",status)
        self.assertEqual(result.returncode,1 if status=="INCONCLUSIVE" else 0,result.stderr)
        cert.write_bytes(result.stdout)
        return source,cert

    def options(self,case,status,source,cert):
        return [source,"--input-sha256",pin(source),"--schema-sha256",pin(BOX_SCHEMA),
                "--certificate",cert,"--certificate-sha256",pin(cert),"--certificate-schema-sha256",pin(CERT_SCHEMA),
                "--cvr-schema-sha256",pin(SCHEMA),"--claim-id",case,"--source-commit","a"*40,"--expect-status",status]

    def export(self,case,status,source=None,cert=None):
        if source is None:source,cert=self.inputs(case,status)
        out=self.work/(case+"-archive")
        result=cli("axiom.box_record","export",*self.options(case,status,source,cert),"--output-dir",out)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(set(x.name for x in out.iterdir()),{"record.json","report.json","assertion.json","certificate.json"})
        self.assertEqual(pin(out/"assertion.json"),pin(source));self.assertEqual(pin(out/"certificate.json"),pin(cert))
        standalone=cli("axiom.box_certificate","verify",source,"--input-sha256",pin(source),"--schema-sha256",pin(BOX_SCHEMA),
                       "--certificate",cert,"--certificate-sha256",pin(cert),"--certificate-schema-sha256",pin(CERT_SCHEMA))
        self.assertEqual(standalone.returncode,0,standalone.stderr)
        self.assertEqual(standalone.stdout,(out/"report.json").read_bytes())
        return out

    def replay(self,out,status,case=None,extras=(),module="axiom.box_record"):
        case=case or out.name.removesuffix("-archive")
        rec=out/"record.json";report=out/"report.json"
        return cli(module,"recheck",*self.options(case,status,out/"assertion.json",out/"certificate.json"),
                   "--record",rec,"--record-sha256",pin(rec),"--report",report,"--report-sha256",pin(report),*extras)

    def rejected(self,result):
        self.assertEqual((result.returncode,result.stdout),(2,b""),result.stderr)
        self.assertNotIn(b"Traceback",result.stderr)

    def test_actual_records_and_independent_recheck(self):
        for case,status in (("sum-squares","ACCEPTED"),("asymmetric","ACCEPTED"),("negative","REJECTED")):
            out=self.export(case,status)
            result=self.replay(out,status);self.assertEqual(result.returncode,0,result.stderr)
            check=json.loads(result.stdout);self.assertEqual(check["recorded_status"],status)
            self.assertEqual(check["nonnegativity_established"],status=="ACCEPTED")
            self.assertFalse(check["canonical_promotion_authorized"])
            record=json.loads((out/"record.json").read_bytes());self.assertEqual(record["verification"]["method"],"formal_proof")
            args=SimpleNamespace(assertion=out/"assertion.json",input_sha256=pin(out/"assertion.json"),
                schema_sha256=pin(BOX_SCHEMA),certificate=out/"certificate.json",certificate_sha256=pin(out/"certificate.json"),
                certificate_schema_sha256=pin(CERT_SCHEMA),cvr_schema_sha256=pin(SCHEMA),claim_id=case,source_commit="a"*40,
                expect_status=status,record=out/"record.json",record_sha256=pin(out/"record.json"),
                report=out/"report.json",report_sha256=pin(out/"report.json"))
            with patch("axiom.box_certificate.produce_box",side_effect=AssertionError("producer called")), \
                 patch("axiom.bernstein_box.normalize",side_effect=AssertionError("producer normalize called")), \
                 patch("axiom.bernstein_box.tensor_coefficients",side_effect=AssertionError("producer coefficient conversion called")), \
                 patch("axiom.bernstein_box.split_tensor",side_effect=AssertionError("producer splitter called")):
                self.assertEqual(recheck(args),check)
            self.rejected(self.replay(out,status,module="axiom.identity_record"))
            self.rejected(self.replay(out,status,module="axiom.interval_record"))

    def test_full_coordinated_forgery(self):
        out=self.export("sum-squares","ACCEPTED")
        rec=out/"record.json";rep=out/"report.json";cert=out/"certificate.json"
        original=json.loads(rec.read_bytes());oldreport=rep.read_bytes();oldcert=cert.read_bytes()
        def rehash(record):
            record.pop("record_id",None)
            record["record_id"]="cvr:box-nonnegativity:"+digest(encoded(record))
            rec.write_bytes(encoded(record)+b"\n")
        for change in (lambda r:r["verification"].update(status="REJECTED"),
                       lambda r:r["claim"]["reference"].update(kind="library_entity"),
                       lambda r:r["verification"]["backend"].update(name="some other checker"),
                       lambda r:r["verification"]["subject"][0].update(path="../escape"),
                       lambda r:r["provenance"].update(source_commit="b"*40),
                       lambda r:r["verification"].update(started_at="2099-01-01T00:00:00Z"),
                       lambda r:r.update(created_at="2000-01-01T00:00:00Z")):
            record=copy.deepcopy(original);change(record);rehash(record)
            self.rejected(self.replay(out,"ACCEPTED"))
        report=json.loads(oldreport);report["independent_integer_operations"]+=1
        rep.write_bytes(encoded(report)+b"\n")
        record=copy.deepcopy(original);record["verification"]["report"]["sha256"]=pin(rep);rehash(record)
        self.rejected(self.replay(out,"ACCEPTED"))
        for change in (lambda d:d["leaves"].pop(),lambda d:d["leaves"][0]["coefficients"][0][0].update(num=2)):
            bad=json.loads(oldcert);change(bad);cert.write_bytes(encoded(bad)+b"\n")
            report["certificate_sha256"]=pin(cert);rep.write_bytes(encoded(report)+b"\n")
            record["verification"]["subject"][1]["sha256"]=pin(cert);record["verification"]["report"]["sha256"]=pin(rep);rehash(record)
            self.rejected(self.replay(out,"ACCEPTED"))

    def test_alternate_witness_and_no_proof_record(self):
        source,cert=self.inputs("negative","REJECTED")
        c=json.loads(cert.read_bytes());c["counterexample"]={"assignment":{"x":{"num":-1,"den":4},"y":{"num":0,"den":1}},"value":{"num":-3,"den":16}}
        cert.write_bytes(encoded(c)+b"\n")
        out=self.export("negative","REJECTED",source,cert)
        self.assertEqual(self.replay(out,"REJECTED").returncode,0)
        source,cert=self.inputs("unresolved","INCONCLUSIVE")
        target=self.work/"not-proof"
        self.rejected(cli("axiom.box_record","export",*self.options("unresolved","ACCEPTED",source,cert),"--output-dir",target))
        self.assertFalse(target.exists())

    def test_wrong_pins_expected_status_and_no_overwrite(self):
        out=self.export("sum-squares","ACCEPTED")
        for flag in ("--input-sha256","--schema-sha256","--certificate-sha256","--certificate-schema-sha256",
                     "--cvr-schema-sha256","--report-sha256","--record-sha256"):
            self.rejected(self.replay(out,"ACCEPTED",extras=(flag,"0"*64)))
        self.rejected(self.replay(out,"REJECTED"))
        self.rejected(cli("axiom.box_record","export",*self.options("sum-squares","ACCEPTED",out/"assertion.json",out/"certificate.json"),"--output-dir",out))
