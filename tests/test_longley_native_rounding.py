"""Existing-profile checks of exact decimal bounds from a pinned research report."""
from fractions import Fraction
from hashlib import sha256
import json
from math import prod
from pathlib import Path
import unittest
from unittest.mock import patch

from axiom.bernstein_certificate import (
    CERT_SCHEMA, INTERVAL_SCHEMA, certificate_verification_report,
)
from axiom.exact import encoded

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "examples/longley-native-rounding"
SOURCE = ROOT / "research/longley-replay/report.json"
SOURCE_PIN = "cf8f06e852e0f934b9901b65b0c6fc4315edeb0e483a932906e15de383b2320a"
PLAN_PIN = "c05aa31b3e60dc7a48e3e011529d6f726af37433debb63660dd6aa6210bb4716"
REPORT_PINS = {
    "longley-published-lower": "ae97009f19aba6e9b2e07f0481e2c1b19a036ca192074a2c993ff75ddf63cd83",
    "longley-published-upper": "9d6e50d811758b68962799982d926249241e0509a298e4b522851540e8330137",
    "longley-adjacent-higher-false-lower": "f90cf50687fe21e6a5de7b11122de1dbc3a5b62ca01d5ce0ecfbf275e05108c1",
}
EXPECTED = {
    "longley-published-lower": ("0.995479004577296", True, "ACCEPTED"),
    "longley-published-upper": ("0.995479004577296", False, "ACCEPTED"),
    "longley-adjacent-higher-false-lower": ("0.995479004577297", True, "REJECTED"),
}


def digest(raw):
    return sha256(raw).hexdigest()


def exact_const_tree(node):
    """Independent scalar evaluator, not any AXIOM checker or fixture writer."""
    op = node["op"]
    if op == "const":
        if set(node) != {"op", "value"}:
            raise ValueError("unexpected constant fields")
        val = node["value"]
        if not (val["den"] == 1 and type(val["num"]) is int and abs(val["num"]) <= 10**9):
            raise ValueError("invalid bounded integer literal")
        return val["num"]
    if op == "pow":
        if not 0 <= node["exponent"] <= 8:
            raise ValueError("invalid power")
        return exact_const_tree(node["base"]) ** node["exponent"]
    if op not in ("add", "mul"):
        raise ValueError("unexpected variable or operation")
    values = tuple(exact_const_tree(item) for item in node["args"])
    return sum(values) if op == "add" else prod(values)


class LongleyNativeRounding(unittest.TestCase):
    def setUp(self):
        raw = SOURCE.read_bytes()
        self.assertEqual(digest(raw), SOURCE_PIN)
        self.source = json.loads(raw)
        design = (BASE / "frozen-design.json").read_bytes()
        self.assertEqual(digest(design), PLAN_PIN)
        self.plan = json.loads(design)
        self.schema = INTERVAL_SCHEMA.read_bytes()
        self.cs = CERT_SCHEMA.read_bytes()

    def fixture(self, name, kind):
        return (BASE / f"{name}-{kind}.json").read_bytes()

    def test_exact_source_binding_and_statement(self):
        self.assertEqual(self.plan["source_report_sha256"], SOURCE_PIN)
        self.assertEqual(self.source["source_sha256"], self.plan["source_data_sha256"])
        self.assertFalse(self.source["native_axiom_profile_executed"])
        sse = Fraction(self.source["sse"])
        sst = Fraction(self.source["sst"])
        q = Fraction(self.source["r_squared"])
        self.assertGreater(sse, 0)
        self.assertGreater(sst, sse)
        self.assertEqual(q, 1 - sse/sst)
        p = sse.denominator * sst
        a = p - sse.numerator
        self.assertEqual((a.denominator, p.denominator), (1, 1))
        self.assertEqual((str(a), str(p)), (self.plan["A"], self.plan["P"]))
        for name, (claim, lower, status) in EXPECTED.items():
            with self.subTest(name=name):
                row = self.plan["claims"][name]
                self.assertEqual((row["display"], row["side"], row["expected_status"]),
                                 (claim, "lower" if lower else "upper", status))
                published = Fraction(claim)
                half = Fraction(1, 2 * 10**15)
                endpoint = published - half if lower else published + half
                # Independently derive margin as a rational interval distance,
                # not the expression generator's integer cross-products.
                distance = q - endpoint if lower else endpoint - q
                margin = distance * p * (2 * 10**15) - 1
                self.assertEqual(margin.denominator, 1)
                self.assertEqual(str(margin), row["margin_after_subtract_one"])
                self.assertEqual(margin >= 0, status == "ACCEPTED")
                self.assertTrue(distance > 0 if status == "ACCEPTED" else distance < 0)
                raw = self.fixture(name, "assertion")
                self.assertEqual(digest(raw), row["assertion_sha256"])
                assertion = json.loads(raw)
                self.assertEqual(assertion["claim_id"], name)
                self.assertEqual(assertion["interval"], {"lower": {"num": 0, "den": 1}, "upper": {"num": 1, "den": 1}})
                terms = assertion["polynomial"]["args"]
                self.assertEqual(assertion["polynomial"]["op"], "add")
                self.assertEqual(len(terms), 3)
                # Reconstruct actual operand products and constants, not just
                # their final difference, to guard against wrong source mapping.
                scaled_a = a * (2 * 10**15)
                scaled_endpoint = endpoint * p * (2 * 10**15)
                wanted = (scaled_a, -scaled_endpoint, -1) if lower else (
                    scaled_endpoint, -scaled_a, -1)
                self.assertEqual(tuple(exact_const_tree(x) for x in terms), wanted)
                self.assertEqual(exact_const_tree(assertion["polynomial"]), margin)

    def test_actual_native_reports(self):
        self.assertEqual(digest(self.schema), self.plan["assertion_schema_sha256"])
        self.assertEqual(digest(self.cs), self.plan["certificate_schema_sha256"])
        for name, (_, _, status) in EXPECTED.items():
            with self.subTest(name=name), patch("axiom.bernstein_certificate.produce_interval",
                                              side_effect=AssertionError("producer forbidden")):
                raw = self.fixture(name, "assertion")
                cert = self.fixture(name, "certificate")
                report = self.fixture(name, "report")
                self.assertEqual(digest(report), REPORT_PINS[name])
                row = self.plan["claims"][name]
                self.assertEqual(digest(cert), row["certificate_sha256"])
                actual = certificate_verification_report(
                    raw, self.schema, cert, self.cs, row["assertion_sha256"],
                    digest(self.schema), digest(self.cs), row["certificate_sha256"])
                self.assertEqual(actual["status"], "CERTIFICATE_VALID")
                self.assertEqual(actual["verified_outcome"], status)
                self.assertEqual(actual["nonnegativity_established"], status == "ACCEPTED")
                for flag in ("canonical_promotion_authorized", "scientific_truth_established",
                             "producer_authenticated"):
                    self.assertFalse(actual[flag])
                self.assertEqual(encoded(actual) + b"\n", report)

    def test_repinned_corrupt_certificate_refused(self):
        for name in ("longley-published-lower", "longley-adjacent-higher-false-lower"):
            raw = self.fixture(name, "assertion")
            certificate = json.loads(self.fixture(name, "certificate"))
            if certificate["status"] == "ACCEPTED":
                certificate["root_bernstein_coefficients"][0]["num"] += 1
                certificate["leaves"][0]["coefficients"][0]["num"] += 1
            else:
                certificate["counterexample"]["value"]["num"] += 1
            changed = encoded(certificate) + b"\n"
            with self.subTest(name=name), self.assertRaises(ValueError):
                certificate_verification_report(
                    raw, self.schema, changed, self.cs, digest(raw), digest(self.schema),
                    digest(self.cs), digest(changed))

    def test_wrong_assertion_pin_refused(self):
        name = "longley-published-lower"
        raw = self.fixture(name, "assertion")
        cert = self.fixture(name, "certificate")
        with self.assertRaises(ValueError):
            certificate_verification_report(raw, self.schema, cert, self.cs,
                                            "0"*64, digest(self.schema), digest(self.cs), digest(cert))
