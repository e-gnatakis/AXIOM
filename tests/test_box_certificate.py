"""Independently verify exact tensor and complete prefix partition evidence."""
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
from axiom.box_certificate import CERT_SCHEMA,FORMAT,independent_verify,MAX_CERTIFICATE
from axiom.bernstein_box import BOX_SCHEMA,verify as producer

ROOT=Path(__file__).resolve().parents[1]
def pin(p):return digest(p.read_bytes())
def c(n,d=1):return {"op":"const","value":{"num":n,"den":d}}
def v(n):return {"op":"var","name":n}
def add(*a):return {"op":"add","args":list(a)}
def mul(*a):return {"op":"mul","args":list(a)}
def power(a,n):return {"op":"pow","base":a,"exponent":n}
def wire(q):return {"num":q.numerator,"den":q.denominator}

class BoxCertificateTests(unittest.TestCase):
    def setUp(self):
        work=tempfile.TemporaryDirectory();self.addCleanup(work.cleanup);self.cert=Path(work.name)/"cert.json"

    def cli(self,mode,name,extras=()):
        p=ROOT/"examples/bivariate-nonnegativity"/(name+".json")
        args=[sys.executable,"-m","axiom.box_certificate",mode,str(p),"--input-sha256",pin(p),
              "--schema-sha256",pin(BOX_SCHEMA),"--certificate-schema-sha256",pin(CERT_SCHEMA)]
        if mode=="verify": args+=["--certificate",str(self.cert),"--certificate-sha256",pin(self.cert)]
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
        for name,status in (("sum-squares","ACCEPTED"),("asymmetric","ACCEPTED"),("negative","REJECTED")):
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

    def test_repinned_partition_axis_tensor_forgery(self):
        source=self.create("asymmetric","ACCEPTED")
        for change in (
                lambda d:d["root_tensor_coefficients"][1][1].update(num=0),
                lambda d:d["leaves"][0]["coefficients"][0][0].update(num=9),
                lambda d:d["leaves"].pop(),
                lambda d:d["leaves"].reverse(),
                lambda d:d["leaves"][0].update(path="0"),
                lambda d:d["leaves"][0].update(path="02"),
                lambda d:d["leaves"][0].update(path="0"*9),
                lambda d:d["leaves"][0]["box"].reverse(),
                lambda d:d["leaves"][0]["box"][0].update(upper={"num":2,"den":1}),
                lambda d:d["leaves"][0]["box"][0].update(lower={"num":0,"den":1}),
                lambda d:d["box"].reverse(),
                lambda d:d["variables"].reverse(),
                lambda d:d["leaves"][0]["coefficients"].pop(),
                lambda d:d["leaves"][0]["coefficients"][0].pop(),
                lambda d:d["leaves"].append(copy.deepcopy(d["leaves"][0])),
                lambda d:d.update(assertion_sha256="0"*64),
                lambda d:d.update(certificate_schema_sha256="0"*64)):
            cert=copy.deepcopy(source);change(cert)
            self.cert.write_bytes(encoded(cert)+b"\n")
            self.rejected(self.cli("verify","asymmetric"))
        self.cert.write_bytes(encoded(source));self.rejected(self.cli("verify","asymmetric"))
        self.cert.write_bytes(b" "* (MAX_CERTIFICATE+1));self.rejected(self.cli("verify","asymmetric"))

    def test_alternate_exact_rational_witness_and_wrong_pins(self):
        original=self.create("negative","REJECTED")
        alternative=copy.deepcopy(original)
        alternative["counterexample"]={"assignment":{"x":{"num":-1,"den":4},"y":{"num":0,"den":1}},"value":{"num":-3,"den":16}}
        self.cert.write_bytes(encoded(alternative)+b"\n")
        self.assertEqual(self.cli("verify","negative").returncode,0)
        for change in (lambda d:d["counterexample"]["value"].update(num=-5),
                       lambda d:d["counterexample"]["assignment"]["x"].update(num=2,den=1),
                       lambda d:d["counterexample"]["assignment"]["y"].update(num=1,den=1),
                       lambda d:d["counterexample"]["assignment"]["x"].update(num=-2,den=8),
                       lambda d:d["counterexample"]["assignment"].update(z={"num":0,"den":1})):
            cert=copy.deepcopy(alternative);change(cert);self.cert.write_bytes(encoded(cert)+b"\n")
            self.rejected(self.cli("verify","negative"))
        self.cert.write_bytes(encoded(original)+b"\n")
        for flag in ("--input-sha256","--schema-sha256","--certificate-schema-sha256","--certificate-sha256"):
            self.rejected(self.cli("verify","negative",(flag,"0"*64)))

    def test_independent_integer_transform_no_producer_and_differential(self):
        raw=(ROOT/"examples/bivariate-nonnegativity/sum-squares.json").read_bytes()
        s=BOX_SCHEMA.read_bytes();cs=CERT_SCHEMA.read_bytes()
        cert=self.create("sum-squares","ACCEPTED")
        with patch("axiom.box_certificate.produce_box",side_effect=AssertionError("producer called")), \
             patch("axiom.bernstein_box.normalize",side_effect=AssertionError("producer normalization called")), \
             patch("axiom.bernstein_box.tensor_coefficients",side_effect=AssertionError("producer tensor transform called")), \
             patch("axiom.bernstein_box.split_tensor",side_effect=AssertionError("producer subdivision called")), \
             patch("axiom.bernstein_box.check_cover",side_effect=AssertionError("producer coverage called")):
            status,_=independent_verify(raw,s,cert,cs,digest(raw),digest(s),digest(cs))
        self.assertEqual(status,"ACCEPTED")
        rng=random.Random(137);count=0
        for i in range(40):
            box=tuple((Fraction(rng.randrange(-7,0),rng.randrange(1,5)),Fraction(rng.randrange(1,8),rng.randrange(1,5))) for _ in range(2))
            (a,b),(d,e)=box;cx=(a+b)/2;cy=(d+e)/2
            poly=add(power(add(v("x"),c(-cx.numerator,cx.denominator)),2),power(add(v("y"),c(-cy.numerator,cy.denominator)),2),(c(0) if i%2 else c(-1,4)))
            doc={"format":"AXIOM-BIVARIATE-NONNEGATIVITY/0.1","claim_id":"oracle","variables":["x","y"],
                 "box":[{"lower":wire(a),"upper":wire(b)} for a,b in box],"polynomial":poly}
            raw=json.dumps(doc).encode();r=producer(raw,s)
            self.assertNotEqual(r["status"],"INCONCLUSIVE")
            cert={k:r[k] for k in ("claim_id","variables","box","status","root_tensor_coefficients","counterexample")}
            cert["leaves"]=None if r["leaves"] is None else [{k:v for k,v in l.items() if k!="status"} for l in r["leaves"]]
            cert.update(format=FORMAT,assertion_sha256=digest(raw),assertion_schema_sha256=digest(s),certificate_schema_sha256=digest(cs))
            status,_=independent_verify(raw,s,cert,cs,digest(raw),digest(s),digest(cs));self.assertEqual(status,r["status"]);count+=1
        self.assertEqual(count,40)
