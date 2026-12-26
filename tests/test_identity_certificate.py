"""Portable polynomial certificates independently checked by integer convolution."""
import copy
import hashlib
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from axiom.exact import encoded,digest
from axiom.identity_certificate import CERT_SCHEMA,FORMAT,independent_verify,MAX_CERTIFICATE
from axiom.polynomial_identity import IDENTITY_SCHEMA,verify as producer

ROOT=Path(__file__).resolve().parents[1]
def pin(p):return digest(p.read_bytes())
def v(name):return {"op":"var","name":name}
def c(n,d=1):return {"op":"const","value":{"num":n,"den":d}}
def add(*a):return {"op":"add","args":list(a)}
def mul(*a):return {"op":"mul","args":list(a)}

class CertificateTests(unittest.TestCase):
    def setUp(self):
        work=tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.cert=Path(work.name)/"certificate.json"

    def cli(self,mode,name,extra=()):
        p=ROOT/"examples/polynomial-identity"/(name+".json")
        args=[sys.executable,"-m","axiom.identity_certificate",mode,str(p),"--input-sha256",pin(p),
              "--schema-sha256",pin(IDENTITY_SCHEMA),"--certificate-schema-sha256",pin(CERT_SCHEMA)]
        if mode=="verify":
            args+=["--certificate",str(self.cert),"--certificate-sha256",pin(self.cert)]
        return subprocess.run(args+list(extra),capture_output=True,timeout=30)

    def rejected(self,r):
        self.assertEqual((r.returncode,r.stdout),(2,b""),r.stderr)
        self.assertNotIn(b"Traceback",r.stderr)

    def test_actual_certificates_and_nonproof(self):
        for name,status in (("distributive","ACCEPTED"),("binomial","ACCEPTED"),("off-by-one","REJECTED")):
            r=self.cli("create",name,("--expect-status",status))
            self.assertEqual(r.returncode,0,r.stderr)
            self.cert.write_bytes(r.stdout)
            self.assertEqual(json.loads(r.stdout)["status"],status)
            a=self.cli("verify",name)
            self.assertEqual(a.returncode,0,a.stderr)
            result=json.loads(a.stdout)
            self.assertEqual(result["verified_outcome"],status)
            self.assertFalse(result["canonical_promotion_authorized"])
        result=self.cli("create","resource",("--expect-status","INCONCLUSIVE"))
        self.assertEqual(result.returncode,1,result.stderr)
        self.assertFalse(json.loads(result.stdout)["certificate_issued"])
        self.cert.write_bytes(result.stdout)
        self.rejected(self.cli("verify","resource"))

    def test_repinned_mutations_and_legitimate_alternative_witness(self):
        result=self.cli("create","off-by-one",("--expect-status","REJECTED"))
        self.assertEqual(result.returncode,0,result.stderr)
        original=json.loads(result.stdout)
        for change in (
                lambda d:d["left_terms"][0]["coefficient"].update(num=9),
                lambda d:d["right_terms"].reverse(),
                lambda d:d["difference_terms"][0]["powers"].update(x=1),
                lambda d:d["difference_terms"][0]["coefficient"].update(num=-2,den=2),
                lambda d:d["counterexample"]["left"].update(num=9),
                lambda d:d["counterexample"]["assignment"]["x"].update(num=0),
                lambda d:d["counterexample"]["assignment"]["x"].update(num=9),
                lambda d:d["counterexample"]["assignment"].update(z={"num":0,"den":1}),
                lambda d:d["left_terms"][0]["powers"].update(x=2.0),
                lambda d:d.update(assertion_sha256="0"*64),
                lambda d:d.update(certificate_schema_sha256="0"*64),
                lambda d:d.update(status="ACCEPTED",counterexample=None,difference_terms=[]),
                lambda d:d.update(extra="ignore")):
            forged=copy.deepcopy(original);change(forged)
            self.cert.write_bytes(encoded(forged)+b"\n")
            self.rejected(self.cli("verify","off-by-one"))
        # Alternative valid witness is legitimate, not a byte-for-byte producer match.
        alternative=copy.deepcopy(original)
        alternative["counterexample"]={"assignment":{"x":{"num":2,"den":1},"y":{"num":1,"den":1}},
                                       "left":{"num":27,"den":1},"right":{"num":31,"den":1}}
        self.cert.write_bytes(encoded(alternative)+b"\n")
        self.assertEqual(self.cli("verify","off-by-one").returncode,0)
        self.rejected(self.cli("verify","binomial"))
        self.cert.write_bytes(encoded(alternative))
        self.rejected(self.cli("verify","off-by-one"))
        self.cert.write_bytes(b" "* (MAX_CERTIFICATE+1))
        self.rejected(self.cli("verify","off-by-one"))

    def test_independent_integer_verifier_no_producer_and_resource_forgery(self):
        source=ROOT/"examples/polynomial-identity/binomial.json"
        raw=source.read_bytes();schema=IDENTITY_SCHEMA.read_bytes();cert_schema=CERT_SCHEMA.read_bytes()
        result=self.cli("create","binomial",("--expect-status","ACCEPTED"))
        cert=json.loads(result.stdout)
        with patch("axiom.identity_certificate.produce_identity_result",side_effect=AssertionError("producer called")), \
             patch("axiom.polynomial_identity.normalize",side_effect=AssertionError("normalizer called")):
            status,_=independent_verify(raw,schema,cert,cert_schema,pin(source),pin(IDENTITY_SCHEMA),pin(CERT_SCHEMA))
        self.assertEqual(status,"ACCEPTED")
        for pins in (("0"*64,pin(IDENTITY_SCHEMA),pin(CERT_SCHEMA)),(pin(source),"0"*64,pin(CERT_SCHEMA)),(pin(source),pin(IDENTITY_SCHEMA),"0"*64)):
            with self.assertRaisesRegex(ValueError,"raw input/schema digest"):
                independent_verify(raw,schema,cert,cert_schema,*pins)
        resource=ROOT/"examples/polynomial-identity/resource.json"
        forged=copy.deepcopy(cert);forged.update(claim_id="resource",assertion_sha256=pin(resource))
        self.cert.write_bytes(encoded(forged)+b"\n")
        self.rejected(self.cli("verify","resource"))

    def test_random_rational_certificate_differential(self):
        rng=random.Random(137);schema=IDENTITY_SCHEMA.read_bytes();cs=CERT_SCHEMA.read_bytes()
        for i in range(50):
            factors=[add(mul(c(rng.choice([-3,-1,1,3]),rng.choice([2,4,5])),v("x")),
                         mul(c(rng.choice([-3,-1,1,3]),rng.choice([2,4,5])),v("y")),c(rng.randrange(-3,4))) for _ in range(3)]
            left=mul(*factors)
            right=mul(*reversed(factors)) if i%2 else add(left,c(1,3))
            doc={"format":"AXIOM-POLYNOMIAL-IDENTITY/0.1","claim_id":"oracle","variables":["x","y"],"left":left,"right":right}
            raw=json.dumps(doc).encode()
            result=producer(raw,schema)
            cert={k:result[k] for k in ("claim_id","variables","status","left_terms","right_terms","difference_terms","counterexample")}
            cert.update(format=FORMAT,assertion_sha256=digest(raw),assertion_schema_sha256=digest(schema),certificate_schema_sha256=digest(cs))
            status,_=independent_verify(raw,schema,cert,cs,digest(raw),digest(schema),digest(cs))
            self.assertEqual(status,"ACCEPTED" if i%2 else "REJECTED")
