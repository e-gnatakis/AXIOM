"""Independently verify exact Bernstein coefficient and dyadic coverage evidence."""
import copy
from fractions import Fraction
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from axiom.exact import digest,encoded
from axiom.bernstein_certificate import CERT_SCHEMA,FORMAT,independent_verify,MAX_CERTIFICATE
from axiom.bernstein_interval import INTERVAL_SCHEMA,verify as producer

ROOT=Path(__file__).resolve().parents[1]
def pin(p):return digest(p.read_bytes())
def c(n,d=1):return {"op":"const","value":{"num":n,"den":d}}
def v():return {"op":"var","name":"x"}
def add(*a):return {"op":"add","args":list(a)}
def mul(*a):return {"op":"mul","args":list(a)}
def power(a,n):return {"op":"pow","base":a,"exponent":n}
def wire(q):return {"num":q.numerator,"den":q.denominator}

class IntervalCertificateTests(unittest.TestCase):
    def setUp(self):
        work=tempfile.TemporaryDirectory();self.addCleanup(work.cleanup);self.cert=Path(work.name)/"cert.json"

    def cli(self,mode,name,extras=()):
        p=ROOT/"examples/polynomial-nonnegativity"/(name+".json")
        args=[sys.executable,"-m","axiom.bernstein_certificate",mode,str(p),"--input-sha256",pin(p),
              "--schema-sha256",pin(INTERVAL_SCHEMA),"--certificate-schema-sha256",pin(CERT_SCHEMA)]
        if mode=="verify":args+=["--certificate",str(self.cert),"--certificate-sha256",pin(self.cert)]
        return subprocess.run(args+list(extras),capture_output=True,timeout=30)

    def rejected(self,r):
        self.assertEqual((r.returncode,r.stdout),(2,b""),r.stderr)
        self.assertNotIn(b"Traceback",r.stderr)

    def create(self,name,status):
        r=self.cli("create",name,("--expect-status",status))
        self.assertEqual(r.returncode,0,r.stderr)
        self.cert.write_bytes(r.stdout)
        return json.loads(r.stdout)

    def test_actual_proof_refutation_and_no_certificate(self):
        for name,status in (("square","ACCEPTED"),("negative","REJECTED")):
            cert=self.create(name,status)
            result=self.cli("verify",name)
            self.assertEqual(result.returncode,0,result.stderr)
            checked=json.loads(result.stdout)
            self.assertEqual(checked["verified_outcome"],status)
            self.assertEqual(checked["nonnegativity_established"],status=="ACCEPTED")
            self.assertFalse(checked["canonical_promotion_authorized"])
        result=self.cli("create","unresolved",("--expect-status","INCONCLUSIVE"))
        self.assertEqual(result.returncode,1,result.stderr)
        self.assertFalse(json.loads(result.stdout)["certificate_issued"])
        self.cert.write_bytes(result.stdout)
        self.rejected(self.cli("verify","unresolved"))

    def test_repinned_proof_partition_and_coefficient_forgery(self):
        source=self.create("square","ACCEPTED")
        for change in (
                lambda d:d["root_bernstein_coefficients"][1].update(num=1),
                lambda d:d["leaves"][0]["coefficients"][0].update(num=2),
                lambda d:d["leaves"].pop(),
                lambda d:d["leaves"].reverse(),
                lambda d:d["leaves"][1]["lower"].update(num=1,den=2),
                lambda d:d["leaves"][1]["lower"].update(num=-1,den=2),
                lambda d:d["leaves"][0].update(depth=2),
                lambda d:d["leaves"][0].update(depth=1.0),
                lambda d:d["leaves"][0]["upper"].update(num=0,den=2),
                lambda d:d["interval"]["lower"].update(num=-2),
                lambda d:d.update(assertion_sha256="0"*64),
                lambda d:d.update(certificate_schema_sha256="0"*64),
                lambda d:d["leaves"][0]["coefficients"].pop(),
                lambda d:d["leaves"].append(copy.deepcopy(d["leaves"][0]))):
            cert=copy.deepcopy(source);change(cert)
            self.cert.write_bytes(encoded(cert)+b"\n")
            self.rejected(self.cli("verify","square"))
        self.cert.write_bytes(encoded(source));self.rejected(self.cli("verify","square"))
        self.cert.write_bytes(b" "* (MAX_CERTIFICATE+1));self.rejected(self.cli("verify","square"))
        # Claiming a proof for the unresolved square without matching the
        # root and leaf coefficients cannot be legitimized by repinning.
        p=ROOT/"examples/polynomial-nonnegativity/unresolved.json"
        forged=copy.deepcopy(source);forged.update(claim_id="unresolved",assertion_sha256=pin(p),
                                                  interval={"lower":{"num":0,"den":1},"upper":{"num":1,"den":1}})
        self.cert.write_bytes(encoded(forged)+b"\n");self.rejected(self.cli("verify","unresolved"))

    def test_alternate_exact_rational_witness_and_wrong_pins(self):
        original=self.create("negative","REJECTED")
        alternative=copy.deepcopy(original)
        alternative["counterexample"]={"assignment":{"x":{"num":-1,"den":4}},"value":{"num":-3,"den":16}}
        self.cert.write_bytes(encoded(alternative)+b"\n")
        self.assertEqual(self.cli("verify","negative").returncode,0)
        for change in (lambda d:d["counterexample"]["value"].update(num=-4),
                       lambda d:d["counterexample"]["assignment"]["x"].update(num=2,den=1),
                       lambda d:d["counterexample"]["assignment"]["x"].update(num=1,den=1),
                       lambda d:d["counterexample"]["assignment"]["x"].update(num=-2,den=8)):
            cert=copy.deepcopy(alternative);change(cert);self.cert.write_bytes(encoded(cert)+b"\n")
            self.rejected(self.cli("verify","negative"))
        self.cert.write_bytes(encoded(original)+b"\n")
        for flag in ("--input-sha256","--schema-sha256","--certificate-schema-sha256","--certificate-sha256"):
            self.rejected(self.cli("verify","negative",(flag,"0"*64)))

    def test_independent_integer_transform_no_producer_and_differential(self):
        raw=(ROOT/"examples/polynomial-nonnegativity/square.json").read_bytes()
        s=INTERVAL_SCHEMA.read_bytes();cs=CERT_SCHEMA.read_bytes()
        cert=self.create("square","ACCEPTED")
        with patch("axiom.bernstein_certificate.produce_interval",side_effect=AssertionError("producer called")), \
             patch("axiom.bernstein_interval.normalize",side_effect=AssertionError("producer normalization called")), \
             patch("axiom.bernstein_interval.bernstein_coefficients",side_effect=AssertionError("producer coefficient transform called")), \
             patch("axiom.bernstein_interval.bisect_coefficients",side_effect=AssertionError("producer subdivision called")):
            status,_=independent_verify(raw,s,cert,cs,digest(raw),digest(s),digest(cs))
        self.assertEqual(status,"ACCEPTED")
        rng=random.Random(137);count=0
        for i in range(60):
            a=Fraction(rng.randrange(-7,0),rng.randrange(1,5));b=Fraction(rng.randrange(1,8),rng.randrange(1,5))
            # Positive Bernstein roots from square plus 1; negative constant
            # term controls to make both verdicts broadly represented.
            poly=add(power(add(mul(c(rng.randrange(1,6)),v()),c(rng.randrange(-3,4))),2),c(1 if i%2 else -20))
            doc={"format":"AXIOM-POLYNOMIAL-NONNEGATIVITY/0.1","claim_id":"oracle","variable":"x",
                 "interval":{"lower":wire(a),"upper":wire(b)},"polynomial":poly}
            raw=json.dumps(doc).encode();r=producer(raw,s)
            if r["status"]=="INCONCLUSIVE":continue
            cert={k:r[k] for k in ("claim_id","variable","interval","status","root_bernstein_coefficients","counterexample")}
            cert["leaves"]=None if r["leaves"] is None else [{k:v for k,v in l.items() if k!="status"} for l in r["leaves"]]
            cert.update(format=FORMAT,assertion_sha256=digest(raw),assertion_schema_sha256=digest(s),certificate_schema_sha256=digest(cs))
            status,_=independent_verify(raw,s,cert,cs,digest(raw),digest(s),digest(cs));self.assertEqual(status,r["status"]);count+=1
        self.assertGreaterEqual(count,50)
