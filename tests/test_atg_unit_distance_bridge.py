"""Exact source-conditioned ATG unit-distance replay and independent finite checks."""
from hashlib import sha256
from fractions import Fraction as F
import importlib.util
from itertools import combinations, product
import json
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
CASE = ROOT / "research/atg-unit-distance-bridge"
SOURCE_PIN = "9ee5626546ab41cb9c4fe29adf45e743b7444b34311291d78fbeb0f4405fa6e9"
REPORT_PIN = "f9432aa3a2d6944cae597230361cff9b54748199fbf09d6be02df76ad7436f26"


class AtgUnitDistanceBridgeTests(unittest.TestCase):
    @staticmethod
    def read_fixture(name):
        return (CASE / name).read_bytes()

    @staticmethod
    def load_module():
        spec = importlib.util.spec_from_file_location("atg_unit_distance_bridge", CASE / "replay.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def setUp(self):
        self.raw = self.read_fixture("source-metadata.json")
        self.saved = self.read_fixture("report.json")
        self.assertEqual(sha256(self.raw).hexdigest(), SOURCE_PIN)
        self.assertEqual(sha256(self.saved).hexdigest(), REPORT_PIN)
        self.module = self.load_module()

    def test_exact_native_and_separate_finite_replay(self):
        result = self.module.replay(self.raw, SOURCE_PIN)
        self.assertEqual(self.module.encoded(result)+b"\n", self.saved)
        cases = result["native_cases"]
        self.assertEqual([x["native_status"] for x in cases], ["ACCEPTED", "REJECTED", "REJECTED"])
        self.assertTrue(all(x["repinned_tamper_refused"] and x["scope_flags_false"] for x in cases))
        self.assertEqual(len({x[k] for x in cases for k in ("assertion_sha256", "certificate_sha256",
                                                           "producer_sha256", "verification_sha256")}), 12)
        self.assertIsNone(cases[0]["counterexample"])
        self.assertEqual(cases[1]["counterexample"]["left"], {"num": -6, "den": 1})
        self.assertEqual(cases[1]["counterexample"]["right"], {"num": -2, "den": 1})
        self.assertEqual(cases[2]["counterexample"]["left"], {"num": -4, "den": 1})
        self.assertEqual(cases[2]["counterexample"]["right"], {"num": 0, "den": 1})
        for flag in ("source_binary_rechecked", "source_identity_authenticated",
                     "finite_graph_and_cut_checks_native_verified", "full_atg_theorem_verified",
                     "unit_distance_theorem_verified", "physics_derived", "scientific_truth_established",
                     "producer_authenticated", "canonical_promotion_authorized"):
            self.assertIs(result[flag], False)

    def test_independent_grid_classification_and_rank(self):
        report = json.loads(self.saved)["finite_exact"]
        points = list(product(range(3), repeat=2))
        expected_edges = []
        expected_pairs = []
        for i, j in combinations(range(9), 2):
            a, b = [x-y for x, y in zip(points[i], points[j])]
            unit = abs(a)+abs(b) == 1
            if unit:
                expected_edges.append([i, j])
            expected_pairs.append({"pair": [i, j], "A": a*a+b*b, "B_plus": a*b,
                                   "B_minus": -a*b, "unit_plus": unit, "unit_minus": unit})
        self.assertEqual(report["pairs"], expected_pairs)
        self.assertEqual(report["unit_edges_plus"], expected_edges)
        self.assertEqual(report["unit_edges_minus"], expected_edges)
        self.assertEqual(report["unit_edge_count"], 12)
        self.assertEqual(report["edge_wire_cost_conditional"], 12)
        self.assertEqual(report["degree_sum"], 24)
        degrees = [sum(i in edge for edge in expected_edges) for i in range(9)]
        self.assertEqual(report["degree_sequence"], degrees)
        self.assertEqual(report["local_dimensions"], [2**d for d in degrees])
        self.assertEqual(report["maximum_local_dimension"], 16)
        self.assertEqual([(x["vertices"], x["rank"]) for x in report["exact_cut_ranks"]],
                         [([0], 4), ([4], 16), ([0, 2, 4, 6, 8], 4096)])
        for rank in report["exact_cut_ranks"]:
            s = set(rank["vertices"])
            self.assertEqual(rank["rank"], 2**sum(len(s.intersection(e)) == 1 for e in expected_edges))
            self.assertTrue(rank["equal_or_disjoint_rows"])
        # Reconstruct the unreduced distance at the vertex and endpoints.
        def unreduced(r):
            return (1+r/2)**2+(r/2)**2
        self.assertEqual([unreduced(F(r)) for r in (-2, -1, 0, 2)],
                         [F(1), F(1, 2), F(1), F(5)])
        self.assertEqual(report["coarse_squared_distance_interval"],
                         {"lower": {"num": 1, "den": 2}, "upper": {"num": 5, "den": 1}})
        self.assertEqual(report["coarse_minimizing_r"], {"num": -1, "den": 1})
        self.assertEqual(report["coarse_maximizing_r"], {"num": 2, "den": 1})
        self.assertEqual(report["coarse_unit_witness_r"], {"num": 0, "den": 1})
        self.assertEqual(report["coarse_unit_classification"], "INCONCLUSIVE")
        self.assertTrue(report["negative_edge_count_refuted"])
        self.assertTrue(report["negative_dim_cap_refuted"])

    def test_source_mutation_refused_before_native_execution(self):
        changed = json.loads(self.raw)
        changed["frozen_grid"]["positive_expected"]["unit_edges_each_embedding"] = 13
        forged = (json.dumps(changed, indent=2)+"\n").encode()
        # Even a new self-consistent digest cannot replace the frozen metadata.
        with patch.object(self.module, "native_check") as native:
            with self.assertRaisesRegex(ValueError, "independently frozen"):
                self.module.replay(forged, sha256(forged).hexdigest())
            native.assert_not_called()


if __name__ == "__main__":
    unittest.main()
