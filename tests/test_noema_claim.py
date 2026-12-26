"""Narrow literal mapping of reported normalized quantities, no discourse inference."""
import copy
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from axiom.noema_claim import projection_semantics, map_claim, verify, PALMER_REPORT, NOAA_REPORT

ROOT=Path(__file__).resolve().parents[1]
EXAMPLES=ROOT/"examples/library-plans"
class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.palmer=json.loads((EXAMPLES/"noema-palmer-adelie.json").read_bytes())
        self.noaa=json.loads((EXAMPLES/"noema-noaa-annual.json").read_bytes())

    def test_exact_projection_and_typed_claim_bytes(self):
        for doc,reportpin,claimname in (
                (self.palmer,PALMER_REPORT,"palmer-claim-adelie-accepted.json"),
                (self.noaa,NOAA_REPORT,"noaa-annual-claim-accepted.json")):
            context,value,pin,claimid=projection_semantics(doc)
            self.assertEqual(pin,reportpin)
            self.assertEqual(claimid,"c1")
            archived=(EXAMPLES/claimname).read_bytes()
            claim=json.loads(archived)
            rawpin=claim["source_sha256"]
            # Minimal synthetic report-shaped data to exercise the literal
            # mapping; actual fixed report digests enforced by verify().
            if context=="palmer":
                report={"format":"LIBRARY-PALMER-PENGUINS-BODY-MASS/0.1","mass_unit":"g","source_sha256":rawpin,
                        "species":[{"species":claim["species"],"male_minus_female_mean_g":"49250/73"}]}
            else:
                report={"format":"LIBRARY-NOAA-CO2-DECADE-CONTRAST/0.1","periods":["1980-1989","2010-2019"],
                        "source_sha256":{"co2_annmean_gl.csv":rawpin},"annual":{"difference_ppm":"53.878"}}
            module,typed=map_claim(context,value,report,rawpin)
            self.assertEqual((json.dumps(typed,indent=2)+"\n").encode(),archived)
            with self.assertRaises(ValueError):map_claim(context,value+1,report,rawpin)
            with self.assertRaises(ValueError):map_claim(context,value,report,"0"*64)

    def test_ambiguity_scope_reference_uncertainty_units_and_rational(self):
        changes=[
            lambda d:d.update(profile="NOEMA-DISCOURSE/0.1"),
            lambda d:d.update(context="unreviewed"),
            lambda d:d["records"].append(copy.deepcopy(d["records"][2])),
            lambda d:d["records"].reverse(),
            lambda d:d["participants"].append("a"),
            lambda d:d["participants"].append("0invalid"),
            lambda d:d["records"][2].update(id="x:y"),
            lambda d:d["records"][2].update(id="a"*65),
            lambda d:d["records"][0].update(target="all penguins"),
            lambda d:d["records"][0].update(dimension="population"),
            lambda d:d["records"][1].update(url="https://example.org/result.json"),
            lambda d:d["records"][1].update(id="s1"),
            lambda d:d["records"][2].update(actor="unreviewed"),
            lambda d:d["records"][2].update(certainty="uncertain"),
            lambda d:d["records"][2].update(mode="observed"),
            lambda d:d["records"][2].update(scope="missing"),
            lambda d:d["records"][2].update(evidence=["e1","other"]),
            lambda d:d["records"][2]["statement"].update(unit="kg"),
            lambda d:d["records"][2]["statement"].update(subject="male minus female"),
            lambda d:d["records"][2]["statement"].update(metric="population-mean"),
            lambda d:d["records"][2]["statement"].update(uncertainty={"kind":"unknown"}),
            lambda d:d["records"][2]["statement"].update(uncertainty={"kind":"containing-range","lower":{},"upper":{}}),
            lambda d:d["records"][2]["statement"].update(uncertainty={"kind":"not-stated","variance":0}),
            lambda d:d["records"][2]["statement"].update(value={"numerator":"98500","denominator":"146"}),
            lambda d:d["records"][2]["statement"].update(value={"numerator":"49250.0","denominator":"73"}),
            lambda d:d["records"][2]["statement"].update(value={"numerator":"49250","denominator":"0"}),
            lambda d:d["records"][2]["statement"].update(value={"numerator":49250,"denominator":"73"}),
            lambda d:d["records"][2].update(extra="ignore"),
        ]
        for change in changes:
            doc=copy.deepcopy(self.palmer);change(doc)
            with self.assertRaises(ValueError):projection_semantics(doc)

    def test_noaa_nonintegral_and_pinned_report_replacement(self):
        value=Fraction(1,3)
        report={"format":"LIBRARY-NOAA-CO2-DECADE-CONTRAST/0.1","periods":["1980-1989","2010-2019"],
                "source_sha256":{"co2_annmean_gl.csv":"0"*64},"annual":{"difference_ppm":"1/3"}}
        with self.assertRaisesRegex(ValueError,"nonintegral"):
            map_claim("noaa",value,report,"0"*64)
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"report.json";p.write_text(json.dumps(report))
            norm=EXAMPLES/"noema-noaa-annual.json"
            args=SimpleNamespace(normalized=norm,normalized_sha256=hashlib.sha256(norm.read_bytes()).hexdigest(),
                                 reported_source=p,reported_source_sha256=hashlib.sha256(p.read_bytes()).hexdigest())
            with patch("axiom.noema_claim.annual_claim.verify",side_effect=AssertionError("backend run")):
                with self.assertRaisesRegex(ValueError,"reviewed source URL pin"):verify(args)
