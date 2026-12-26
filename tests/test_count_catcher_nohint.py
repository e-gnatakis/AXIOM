"""Independent finite counting and pinned repository regression fixture."""
import importlib.util
import json
import os
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]
P=ROOT/"research/count-catcher-nohint-replay/replay.py"
spec=importlib.util.spec_from_file_location("nohint_replay",P)
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class NohintReplayTests(unittest.TestCase):
    def test_synthetic_clause_mapping_free_variable(self):
        n,c=m.parse_cnf(b"p cnf 3 2\n1 -2 0\n2 0\n")
        direct=m.bitmask_count(n,c)
        ie,orders=m.inclusion_exclusion(n,c)
        native=m.native_count(n,c)["native_report"]
        self.assertEqual((direct,ie), (2,2))
        self.assertEqual(orders,[6,0])
        self.assertEqual(native["counts"],{"domain":8,"applicable":2,"satisfying":2,"violating":0})

    def test_empty_model_set_not_vacuous(self):
        n,c=m.parse_cnf(b"p cnf 2 2\n1 0\n-1 0\n")
        self.assertEqual(m.bitmask_count(n,c),0)
        self.assertEqual(m.inclusion_exclusion(n,c)[0],0)
        native=m.native_count(n,c)["native_report"]
        self.assertEqual(native["status"],"INCONCLUSIVE")
        self.assertEqual(native["counts"]["applicable"],0)
        self.assertFalse(native["formal_assertion_established"])

    def test_unsupported_and_unpinned_refused(self):
        for raw in [b"p cnf 9 1\n1 0\n",b"p cnf 2 2\n1 0\n",
                    b"p cnf 2 1\n3 0\n",b"p cnf 2 1\n1 -1 0\n",
                    b"p cnf 2 1\n1\n0\n"]:
            with self.assertRaises(ValueError): m.parse_cnf(raw)
        with self.assertRaises(ValueError): m.replay(b"x"*41,b"x"*1679)

    def test_saved_numeric_count_comparisons_recomputed(self):
        saved=json.loads(P.with_name("report.json").read_bytes())
        count=saved["native_finite_grid"]["native_report"]["counts"]["applicable"]
        self.assertEqual(count,196)
        for key in ["native_finite_grid","native_comparison_against_author_expected",
                    "native_comparison_against_adjacent_false_expected"]:
            part=saved[key]
            self.assertEqual(m.digest(m.encode(part["native_report"])),part["native_report_sha256"])
        self.assertEqual(m.compare_count(count,196,"ACCEPTED"),saved["native_comparison_against_author_expected"])
        self.assertEqual(m.compare_count(count,197,"REJECTED"),saved["native_comparison_against_adjacent_false_expected"])
        self.assertFalse(saved["scope"]["cpog_lrat_certificate_checked"])

    @unittest.skipUnless(os.environ.get("AXIOM_NOHINT_CNF") and os.environ.get("AXIOM_NOHINT_EXPECTED"),
                         "requires separately obtained pinned author files")
    def test_actual_external_source(self):
        cnf=Path(os.environ["AXIOM_NOHINT_CNF"]).read_bytes()
        expected=Path(os.environ["AXIOM_NOHINT_EXPECTED"]).read_bytes()
        self.assertEqual(m.encode(m.replay(cnf,expected)),P.with_name("report.json").read_bytes())

if __name__=="__main__":
    unittest.main()
