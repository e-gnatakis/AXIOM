"""Independent finite Paley17 census/mapping and existing resolution replay."""
from itertools import combinations, product
from pathlib import Path
import json
from hashlib import sha256
import unittest

from axiom.exact import encoded
from axiom.resolution import verify, ASSERTION_SCHEMA, EVIDENCE_SCHEMA

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "examples/paley17-normalized"
RESEARCH = ROOT / "research/paley17-replay"
PLAN_PIN = "f766b229237644de358058781486ed7f470c93677fe49dcd0d24e36ab9f92413"
SOURCE_PIN = "3de8b5d8343fc7325b02b25be7d00ca252ea8015a7ede2c3e725ba8920c7c5fe"
SCRIPT_PIN = "847bf7f3bcfc6e312f286c350278a26221f6b1f00c901f0610d69dcc8dc92c85"
REPORT_PINS = {
    "paley17-normalized-red-additional-two": "a6882d0ad95a2b4505715368c4c2c4060a7297df4ddfb51deb403e535754f4fc",
    "paley17-flipped-normalized-false-unsat": "e3a2b14ae92e16c6fbc58060dd9964895fa915ff128a154bb06134587c09f7a8",
}


def read_local(path):
    return path.read_bytes()


def digest(raw):
    return sha256(raw).hexdigest()


def red(a, b):
    # Independent Euler-criterion adjacency, not square-set production code.
    return a != b and pow((a-b) % 17, 8, 17) == 1


def census(flip=None):
    """Independent bitset traversal of all 2^17 candidate vertex masks."""
    adjacency = [sum(1 << b for b in range(17) if red(a, b)) for a in range(17)]
    if flip is not None:
        a, b = flip
        adjacency[a] ^= 1 << b
        adjacency[b] ^= 1 << a
    hist = [0]*7
    red_k4s, blue_k4s = [], []
    for mask in range(1 << 17):
        if mask.bit_count() != 4:
            continue
        selected = [a for a in range(17) if mask & (1 << a)]
        edges = sum((adjacency[a] & mask).bit_count() for a in selected)//2
        hist[edges] += 1
        if edges == 0:
            blue_k4s.append(selected)
        elif edges == 6:
            red_k4s.append(selected)
    return {"four_sets_checked": sum(hist), "histogram_by_red_edge_count_0_to_6": hist,
            "red_K4s": sorted(red_k4s), "blue_K4s": sorted(blue_k4s)}


class Paley17CompositeEvidence(unittest.TestCase):
    def setUp(self):
        report_raw = read_local(RESEARCH / "report.json")
        self.script = read_local(RESEARCH / "replay.py")
        plan_raw = read_local(BASE / "frozen-design.json")
        self.assertEqual(digest(report_raw), SOURCE_PIN)
        self.assertEqual(digest(self.script), SCRIPT_PIN)
        self.assertEqual(digest(plan_raw), PLAN_PIN)
        self.source = json.loads(report_raw)
        self.plan = json.loads(plan_raw)
        self.assertEqual(self.plan["source_report_sha256"], SOURCE_PIN)
        self.assertEqual(self.plan["source_script_sha256"], SCRIPT_PIN)
        self.s = ASSERTION_SCHEMA.read_bytes()
        self.e = EVIDENCE_SCHEMA.read_bytes()

    def fixture(self, name, kind):
        return read_local(BASE / f"{name}-{kind}.json")

    def test_exact_finite_censuses_and_self_authored_replay(self):
        self.assertEqual([x for x in range(1,17) if red(x,0)],
                         self.source["nonzero_square_residues"])
        self.assertEqual(census(), self.source["positive_coloring"])
        negative = dict(self.source["negative_control"])
        flip = tuple(negative.pop("edge_flipped_blue_to_red"))
        self.assertEqual(flip, (2,9))
        self.assertFalse(red(*flip))
        self.assertEqual(census(flip), negative)
        self.assertEqual(self.source["positive_coloring"]["four_sets_checked"], 2380)
        self.assertEqual(self.source["positive_coloring"]["red_K4s"], [])
        self.assertEqual(self.source["positive_coloring"]["blue_K4s"], [])
        self.assertIn([0,1,2,9], negative["red_K4s"])
        # Run exact reviewed repository fixture, not user-supplied executable input.
        ns = {"__name__": "pinned_paley_replay"}
        exec(compile(self.script, "pinned_paley_replay.py", "exec"), ns)
        self.assertEqual(ns["replay"](), self.source)

    def test_complete_reduction_to_normalized_red_edge(self):
        pairs = tuple(combinations(range(17),2))
        swap = {w: (3*w)%17 for w in range(17)}
        self.assertEqual(len(set(swap.values())),17)
        self.assertTrue(all(red(a,b) != red(swap[a],swap[b]) for a,b in pairs))
        red_edges = [pair for pair in pairs if red(*pair)]
        self.assertEqual(len(red_edges),68)
        # Discover inverse by exhaustive integer search independently of replay.
        for u,v in red_edges:
            k = next(x for x in range(1,17) if ((v-u)*x) % 17 == 1)
            t = {w: ((w-u)*k)%17 for w in range(17)}
            self.assertEqual((len(set(t.values())),t[u],t[v]),(17,0,1))
            self.assertTrue(all(red(a,b)==red(t[a],t[b]) for a,b in pairs))
        self.assertEqual(self.source["color_swap_edges_checked"],len(pairs))
        self.assertEqual(self.source["red_edge_affine_maps_checked"],len(red_edges))
        self.assertEqual(self.source["affine_edge_checks"],len(pairs)*len(red_edges))
        neighbors = [v for v in range(17) if red(0,v) and red(1,v)]
        self.assertEqual(neighbors,self.plan["common_neighbors"])
        self.assertEqual(neighbors,[2,9,16])
        self.assertTrue(all(not red(a,b) for a,b in combinations(neighbors,2)))

    def test_native_formula_exactly_matches_normalized_local_selection(self):
        neighbors=[v for v in range(17) if red(0,v) and red(1,v)]
        indices=range(3)
        for case in self.plan["claims"]:
            with self.subTest(case=case["id"]):
                raw=self.fixture(case["id"],"assertion")
                self.assertEqual(digest(raw),case["assertion_sha256"])
                formula=json.loads(raw)
                flip=case["expected"]=="REJECTED"
                self.assertEqual(formula["variables"],["v2","v9","v16"])
                # Expected native clauses derived solely from edge status.
                wanted=[{"id":f"atleast-{neighbors[i]}-{neighbors[j]}","literals":[i+1,j+1]}
                        for i,j in combinations(indices,2)]
                for i,j in combinations(indices,2):
                    a,b=neighbors[i],neighbors[j]
                    if not (red(a,b) ^ (flip and (a,b)==(2,9))):
                        wanted.append({"id":f"nonedge-{a}-{b}","literals":[-(j+1),-(i+1)]})
                self.assertEqual(formula["clauses"],wanted)
                for assignment in product((False,True),repeat=3):
                    satisfies=all(any(assignment[abs(lit)-1]==(lit>0) for lit in c["literals"])
                                  for c in formula["clauses"])
                    chosen=[neighbors[i] for i in indices if assignment[i]]
                    graph_local= len(chosen)>=2 and all(
                        red(a,b) ^ (flip and (a,b)==(2,9)) for a,b in combinations(chosen,2))
                    self.assertEqual(satisfies,graph_local)

    def test_actual_native_positive_and_negative_reports(self):
        self.assertEqual(digest(self.s),self.plan["assertion_schema_sha256"])
        self.assertEqual(digest(self.e),self.plan["evidence_schema_sha256"])
        for case in self.plan["claims"]:
            with self.subTest(case=case["id"]):
                a=self.fixture(case["id"],"assertion")
                ev=self.fixture(case["id"],"evidence")
                saved=self.fixture(case["id"],"report")
                self.assertEqual(digest(a),case["assertion_sha256"])
                self.assertEqual(digest(ev),case["evidence_sha256"])
                self.assertEqual(digest(saved),REPORT_PINS[case["id"]])
                actual=verify(a,self.s,ev,self.e)
                self.assertEqual(actual["status"],case["expected"])
                self.assertEqual(actual["unsatisfiability_established"],case["expected"]=="ACCEPTED")
                self.assertEqual(actual["satisfiability_established"],case["expected"]=="REJECTED")
                self.assertFalse(actual["scientific_truth_established"])
                self.assertFalse(actual["canonical_promotion_authorized"])
                self.assertEqual(encoded(actual)+b"\n", saved)

    def test_wrong_resolution_and_non_satisfying_assignment_are_nonproofs(self):
        pos,neg=self.plan["claims"]
        a=self.fixture(pos["id"],"assertion")
        ev=json.loads(self.fixture(pos["id"],"evidence"))
        ev["steps"][0]["resolvent"]=[1]  # remove a required literal
        report=verify(a,self.s,encoded(ev)+b"\n",self.e)
        self.assertEqual(report["status"],"INCONCLUSIVE")
        self.assertFalse(report["unsatisfiability_established"])
        b=self.fixture(neg["id"],"assertion")
        ev=json.loads(self.fixture(neg["id"],"evidence"))
        ev["assignment"]={"v2":True,"v9":False,"v16":False}
        report=verify(b,self.s,encoded(ev)+b"\n",self.e)
        self.assertEqual(report["status"],"INCONCLUSIVE")
        self.assertFalse(report["satisfiability_established"])
