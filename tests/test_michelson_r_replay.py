"""Fixed source profile, arithmetic and genuine native report replay."""
import importlib.util
import json
import os
from pathlib import Path
import unittest
from fractions import Fraction as F

ROOT=Path(__file__).resolve().parents[1]
P=ROOT/"research/michelson-r-replay/replay.py"
spec=importlib.util.spec_from_file_location("michelson_replay",P)
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class MichelsonReplayTests(unittest.TestCase):
    def test_strict_row_order(self):
        rows=["    Expt  Run  Speed"]+[f"{i+1} {i//20+1} {i%20+1} {1+i}" for i in range(100)]+[""]
        raw=("\n".join(rows)+"\n").encode()
        self.assertEqual(m.parse(raw),list(range(1,101)))
        rows[1],rows[2]=rows[2],rows[1]
        with self.assertRaises(ValueError):
            m.parse(("\n".join(rows)+"\n").encode())

    def test_order_sensitive_exact_statistics(self):
        x=[1,4,2,7]
        y=[4,1,2,7]
        a=m.aggregates(x); b=m.aggregates(y)
        self.assertEqual(a[:3],b[:3])
        self.assertNotEqual(a[3],b[3])
        self.assertEqual(a[2],F(21))
        self.assertEqual(a[3],F(-29,4))

    def test_unpinned_and_degenerate_refused(self):
        with self.assertRaises(ValueError): m.replay(b"x"*m.SOURCE_BYTES)
        with self.assertRaises(ValueError): m.aggregates([3,3])

    def test_archived_native_cases_recomputed(self):
        saved=json.loads(P.with_name("report.json").read_bytes())
        statuses=[]
        for case in saved["native_cases"]:
            actual=m.run_case(case["assertion"],case["expected_status"])
            self.assertEqual(actual,case)
            statuses.append(actual["native_report"]["status"])
        self.assertEqual(statuses,["ACCEPTED"]*4+["REJECTED"])
        self.assertFalse(saved["scope"]["nist_raw_source_replayed"])
        self.assertFalse(saved["scope"]["native_raw_row_reconstruction"])

    @unittest.skipUnless(os.environ.get("AXIOM_MICHELSON_R_SOURCE"),"requires independently obtained pinned R source")
    def test_actual_external_source(self):
        raw=Path(os.environ["AXIOM_MICHELSON_R_SOURCE"]).read_bytes()
        self.assertEqual(m.encoded(m.replay(raw)),P.with_name("report.json").read_bytes())

if __name__=="__main__":
    unittest.main()
