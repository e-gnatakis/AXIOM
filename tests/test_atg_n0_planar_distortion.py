import json
import runpy
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DIR=ROOT/"research/atg-n0-planar-distortion"
SOURCE=ROOT/"research/atg-alpoge-n0-bridge/report.json"
SCHEMAS=ROOT/"src/axiom/schemas"

def make_cases(mod, source_raw, expected, schemas):
    class DistortionTests(unittest.TestCase):
        @classmethod
        def setUpClass(cls):
            cls.report=mod["replay"](source_raw,schemas)
        def test_exact_frozen_report(self):
            self.assertEqual(self.report,expected)
        def test_source_pin_rejects_reformatted_bytes(self):
            with self.assertRaisesRegex(ValueError,"source report pin mismatch"):
                mod["replay"](source_raw+b" ",schemas)
        def test_native_boundaries_and_negative_controls(self):
            r=self.report
            self.assertEqual([v["status"] for v in r["native"]],["ACCEPTED"]*8+["REJECTED"])
            self.assertTrue(all(v["tampered_status"]==v["missing_status"]=="INCONCLUSIVE" for v in r["native"]))
            self.assertEqual([s["pivot_signs"] for s in r["signed_minor_checks"]],[[1,1,-1,1],[1,1,1,1]])
            self.assertEqual(r["strict_lower"],[1,6])
            self.assertEqual(r["upper"],[791,2500])
            self.assertEqual(r["max_residual_numerator"],3164)
            self.assertTrue(all(r["controls"].values()))
            for k in ("optimality_claimed","source_authenticated","rh_grh_verified","full_atg_verified",
                      "physics_derived","inertia_trace_and_compactness_native_verified","canonical_promotion_authorized"):
                self.assertIs(r[k],False)
    return DistortionTests

DistortionTests=make_cases(runpy.run_path(str(DIR/"replay.py")),SOURCE.read_bytes(),
                               json.loads((DIR/"report.json").read_bytes()),SCHEMAS)
