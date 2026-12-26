"""Portable exact common-domain certificate and adversarial independent rechecks."""
from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
from itertools import product
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from jsonschema import ValidationError

from axiom.exact import digest, encoded
from axiom.exact_cli import load_json
from axiom.rational_function_identity import FUNCTION_SCHEMA, verify
from axiom.rational_function_certificate import CERT_SCHEMA, FORMAT, certificate_verification_report
from test_rational_function_identity import (
    assertion, c, v, convolution, difference, expression, evaluate, decode, decoded_terms,
)

EXAMPLES=Path(__file__).resolve().parents[1]/"examples/rational-function-identity"
STATUSES={"removable-pole":"ACCEPTED","off-by-one":"REJECTED","empty-domain":"INCONCLUSIVE",
          "multivariate":"ACCEPTED","degree-limit":"INCONCLUSIVE","distinct-denominators":"REJECTED",
          "two-excluded-points":"ACCEPTED"}

def certificate(raw,source_schema,cert_schema):
    result=verify(raw,source_schema)
    out={k:result[k] for k in ("claim_id","variables","status","domain","operand_terms",
                              "cross_difference_terms","denominator_product_terms","domain_witness")}
    out.update(format=FORMAT,assertion_sha256=digest(raw),assertion_schema_sha256=digest(source_schema),
               certificate_schema_sha256=digest(cert_schema))
    return out

class CertificateTests(unittest.TestCase):
    def setUp(self):
        self.schema=FUNCTION_SCHEMA.read_bytes()
        self.cert_schema=CERT_SCHEMA.read_bytes()

    def recheck(self,raw,cert):
        data=encoded(cert)+b"\n"
        with patch("axiom.rational_function_certificate.produce_result",side_effect=AssertionError("producer disabled")), \
             patch("axiom.rational_function_identity.normalize",side_effect=AssertionError("normalizer disabled")), \
             patch("axiom.rational_function_identity.multiply",side_effect=AssertionError("producer convolution disabled")), \
             patch("axiom.rational_function_identity.witness",side_effect=AssertionError("producer witness disabled")), \
             patch("axiom.rational_function_identity.direct",side_effect=AssertionError("producer evaluation disabled")):
            return certificate_verification_report(raw,self.schema,data,self.cert_schema,digest(raw),digest(self.schema),
                                                   digest(self.cert_schema),digest(data))

    def test_actual_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            for case,status in STATUSES.items():
                source=EXAMPLES/(case+".json")
                raw=source.read_bytes()
                args=[str(source),"--input-sha256",digest(raw),"--schema-sha256",digest(self.schema),
                      "--certificate-schema-sha256",digest(self.cert_schema),"--expect-status",status]
                cmd=[sys.executable,"-m","axiom.rational_function_certificate"]
                got=subprocess.run(cmd+["create",*args],capture_output=True)
                if status=="INCONCLUSIVE":
                    self.assertEqual(got.returncode,1,got.stderr)
                    self.assertFalse(load_json(got.stdout)["certificate_issued"])
                    continue
                self.assertEqual(got.returncode,0,got.stderr)
                path=Path(tmp)/"certificate.json";path.write_bytes(got.stdout)
                checked=subprocess.run(cmd+["verify",*args,"--certificate",str(path),
                                            "--certificate-sha256",digest(got.stdout)],capture_output=True,check=True)
                report=load_json(checked.stdout)
                self.assertEqual(report["verified_outcome"],status)
                self.assertEqual(report,self.recheck(raw,load_json(got.stdout)))
                self.assertTrue(report["common_domain_nonempty_established"])
                for key in ("equal_defined_domains_established","equality_at_undefined_points_established",
                            "canonical_promotion_authorized","scientific_truth_established","producer_authenticated"):
                    self.assertFalse(report[key])

    def test_independent_integer_oracle(self):
        rng=random.Random(93881);counts={}
        for i in range(80):
            names=list("xyz"[:1+i%3]);exps=[e for e in product(range(3),repeat=len(names)) if sum(e)<=2]
            linear=[e for e in exps if sum(e)<=1]
            def sample(pool):
                return {e:k for e in rng.sample(pool,min(3,len(pool))) if (k:=rng.randint(-4,4))}
            if i%3==0:
                q,s,f=sample(linear),sample(linear),sample(linear);p,r=convolution(q,f),convolution(s,f)
            else:
                p,q,r,s=[sample(exps) for _ in range(4)]
            if not q or not s:
                continue
            d=difference(convolution(p,s),convolution(r,q))
            raw=encoded(assertion(names,*(expression(x,names) for x in (p,q,r,s))))+b"\n"
            cert=certificate(raw,self.schema,self.cert_schema)
            result=self.recheck(raw,cert)
            expected="REJECTED" if d else "ACCEPTED"
            self.assertEqual(result["verified_outcome"],expected)
            counts[expected]=counts.get(expected,0)+1
            self.assertEqual(decoded_terms(cert["cross_difference_terms"],names),d)
            self.assertEqual(decoded_terms(cert["denominator_product_terms"],names),convolution(q,s))
            w=cert["domain_witness"]
            point=tuple(decode(w["assignment"][n]) for n in names)
            pv,qv,rv,sv=(evaluate(x,point) for x in (p,q,r,s))
            self.assertTrue(qv and sv)
            self.assertEqual(pv/qv,decode(w["left_value"]))
            self.assertEqual(rv/sv,decode(w["right_value"]))
        self.assertGreaterEqual(sum(counts.values()),65)
        self.assertEqual(set(counts),{"ACCEPTED","REJECTED"})

    def test_alternate_witness_and_rehashed_forgeries(self):
        raw=(EXAMPLES/"off-by-one.json").read_bytes()
        cert=certificate(raw,self.schema,self.cert_schema)
        def pair(n,d=1):return {"num":n,"den":d}
        alt=deepcopy(cert)
        alt["domain_witness"]={"assignment":{"x":pair(2)},"left_numerator":pair(3),
            "left_denominator":pair(1),"right_numerator":pair(4),"right_denominator":pair(1),
            "left_value":pair(3),"right_value":pair(4)}
        self.assertEqual(self.recheck(raw,alt)["verified_outcome"],"REJECTED")
        controls=[
            ("status","ACCEPTED"),("domain","all_reals"),("claim_id","other"),
            ("assertion_sha256","0"*64),("assertion_schema_sha256","0"*64),
            ("certificate_schema_sha256","0"*64),("variables",["y"]),
            ("cross_difference_terms",[]),("denominator_product_terms",[])]
        for field,value in controls:
            bad=deepcopy(cert);bad[field]=value
            with self.assertRaises((ValueError,TypeError,KeyError,ValidationError)):
                self.recheck(raw,bad)
        for key in ("left_numerator","left_denominator","right_numerator","right_denominator","left_value","right_value"):
            bad=deepcopy(cert);bad["domain_witness"][key]=pair(98)
            with self.assertRaises(ValueError):
                self.recheck(raw,bad)
        for key in ("cross_difference_terms","denominator_product_terms"):
            bad=deepcopy(cert);bad[key][0]["coefficient"]["num"]+=1
            with self.assertRaises(ValueError):
                self.recheck(raw,bad)
        bad=deepcopy(cert);bad["operand_terms"]["left_numerator"][0]["coefficient"] = pair(2,2)
        with self.assertRaises(ValueError):
            self.recheck(raw,bad)
        bad=deepcopy(cert);bad["domain_witness"]["assignment"]["x"]=pair(9)
        with self.assertRaises(ValueError):
            self.recheck(raw,bad)
        # Even a coordinated fabricated witness at the removable pole cannot refute.
        bad=deepcopy(cert);bad["domain_witness"]={"assignment":{"x":pair(1)},
            "left_numerator":pair(0),"left_denominator":pair(0),"right_numerator":pair(3),
            "right_denominator":pair(1),"left_value":pair(0),"right_value":pair(3)}
        with self.assertRaisesRegex(ValueError,"denominator is zero"):
            self.recheck(raw,bad)
        # Repin all identities to an actually undefined denominator.
        empty=(EXAMPLES/"empty-domain.json").read_bytes()
        bad=deepcopy(cert);bad["assertion_sha256"]=digest(empty);bad["claim_id"]="empty-domain"
        with self.assertRaisesRegex(ValueError,"identically zero denominator"):
            self.recheck(empty,bad)

    def test_pin_and_noncanonical_bytes(self):
        raw=(EXAMPLES/"removable-pole.json").read_bytes();cert=certificate(raw,self.schema,self.cert_schema)
        data=encoded(cert)+b"\n"
        for idx in range(4):
            pins=[digest(raw),digest(self.schema),digest(self.cert_schema),digest(data)]
            pins[idx]="0"*64
            with self.assertRaises(ValueError):
                certificate_verification_report(raw,self.schema,data,self.cert_schema,*pins)
        with self.assertRaisesRegex(ValueError,"canonical"):
            certificate_verification_report(raw,self.schema,data+b"\n",self.cert_schema,digest(raw),
                digest(self.schema),digest(self.cert_schema),digest(data+b"\n"))
