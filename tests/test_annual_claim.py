"""Independent integer oracle and actual source-to-backend mapping controls."""
import copy
import hashlib
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

from axiom.annual_claim import MAPPING_SCHEMA, FINITE_SCHEMA, compile_claim, parse_annual

ROOT=Path(__file__).resolve().parents[1]
def sha(raw): return hashlib.sha256(raw).hexdigest()


class AnnualClaimTests(unittest.TestCase):
    def setUp(self):
        work=tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.work=Path(work.name)
        self.claim=json.loads((ROOT/"examples/library-plans/noaa-annual-claim-accepted.json").read_bytes())
        self.claim.update(early={"start":2000,"end":2001},later={"start":2010,"end":2011},
                          expected_difference_millippm=10000)
        self.source=b"year,mean,unc\n2000,300.00,0.10\n2001,302.00,0.10\n2010,310.00,0.10\n2011,312.00,0.10\n"

    def run_cli(self,claim=None,source=None,assertion=None,status="ACCEPTED",**pins):
        source=self.source if source is None else source
        claim=copy.deepcopy(self.claim if claim is None else claim)
        claim["source_sha256"]=sha(source)
        if assertion is None:
            assertion=compile_claim(claim,source)[0]
        paths={"claim":json.dumps(claim).encode(),"source":source,"assertion":assertion}
        args={}
        for name,raw in paths.items():
            path=self.work/name
            path.write_bytes(raw)
            args[name]=str(path)
            args[name+"-sha256"]=sha(raw)
        args.update({"mapping-schema-sha256":sha(MAPPING_SCHEMA.read_bytes()),
                     "assertion-schema-sha256":sha(FINITE_SCHEMA.read_bytes()),
                     "expect-status":status})
        args.update(pins)
        return subprocess.run([sys.executable,"-m","axiom.annual_claim",
                               *(x for k,v in args.items() for x in ("--"+k,v))],
                              capture_output=True,timeout=30)

    def rejected(self,result):
        self.assertEqual(result.returncode,2,result.stderr)
        self.assertEqual(result.stdout,b"")
        self.assertNotIn(b"Traceback",result.stderr)

    def test_exact_mapped_positive_negative(self):
        result=self.run_cli()
        self.assertEqual(result.returncode,0,result.stderr)
        report=json.loads(result.stdout)
        self.assertEqual(report["actual_difference_millippm"],10000)
        self.assertEqual(report["status"],"ACCEPTED")
        self.assertFalse(report["raw_measurement_replication"])
        claim=copy.deepcopy(self.claim);claim["expected_difference_millippm"]=10001
        result=self.run_cli(claim=claim,status="REJECTED")
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(json.loads(result.stdout)["finite_result"]["counterexample"]["conclusion_lhs"],10000)
        self.rejected(self.run_cli(claim=claim))

    def test_independent_scaled_integer_oracle(self):
        rng=random.Random(137)
        for _ in range(40):
            vals=[rng.randrange(30000,50000) for _ in range(4)]
            source=("year,mean,unc\n"+"\n".join(f"{year},{v//100}.{v%100:02d},0.10" for year,v in zip((2000,2001,2010,2011),vals))+"\n").encode()
            raw,periods=compile_claim(self.claim,source)
            self.assertEqual([p["mean_millippm"] for p in periods],
                             [5*(vals[0]+vals[1]),5*(vals[2]+vals[3])])
            self.assertEqual(json.loads(raw)["conclusion"]["terms"],{"early":-1,"later":1})

    def test_invalid_source_and_periods(self):
        for source in (self.source.replace(b"mean",b"annual"),self.source+b"2000,300.00,0.01\n",
                       self.source.replace(b"300.00",b"3e2"),self.source.replace(b"0.10",b"-0.10"),
                       self.source.replace(b"300.00",b"0.00"),self.source.replace(b"2000,",b"1999,"),
                       self.source.replace(b"300.00",b"300.001"),self.source.replace(b"\n",b"\x0b")):
            with self.assertRaises(ValueError):
                compile_claim(self.claim,source)
        for update in ({"early":{"start":2001,"end":2000}},{"early":{"start":1900,"end":2000}},
                       {"early":{"start":2000,"end":2010}},{"early":{"start":2011,"end":2011}},
                       {"early":{"start":2000.0,"end":2001}},{"expected_difference_millippm":10000.0}):
            with self.assertRaises(ValueError):
                compile_claim({**self.claim,**update},self.source)
        # 1 centipppm over three years is not integer millippm.
        source=self.source.replace(b"300.00",b"300.01")+b"2002,301.00,0.10\n"
        with self.assertRaisesRegex(ValueError,"not representable"):
            compile_claim({**self.claim,"early":{"start":2000,"end":2002}},source)

    def test_repin_source_assertion_and_wrong_schema(self):
        archived=compile_claim(self.claim,self.source)[0]
        self.rejected(self.run_cli(source=self.source.replace(b"300.00",b"301.00"),assertion=archived))
        forged=json.loads(archived);forged["variables"][0].update(min=300000,max=300000)
        self.rejected(self.run_cli(assertion=(json.dumps(forged,sort_keys=True,indent=2)+"\n").encode()))
        for field in ("claim-sha256","source-sha256","assertion-sha256","mapping-schema-sha256","assertion-schema-sha256"):
            self.rejected(self.run_cli(**{field:"0"*64}))
        for update in ({"unit":"ppm"},{"statistic":"early_minus_later"},{"measurement":"monthly"},
                       {"source_profile":"custom"},{"command":"true"}):
            self.rejected(self.run_cli(claim={**self.claim,**update},assertion=archived))
