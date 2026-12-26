"""Independent pinned public NOEMA CNF projection receiver; no external processes."""
import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from axiom import noema_cnf, resolution
from axiom.exact import digest, encoded

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "examples/noema-cnf"


class NoemaCnfTest(unittest.TestCase):
    def setUp(self):
        oracle = json.loads((FIXTURE / "frozen-oracle.json").read_bytes())
        self.manifest = (FIXTURE / "manifest.json").read_bytes()
        self.bound = (FIXTURE / "bound.json").read_bytes()
        self.kw = dict(manifest_sha256=oracle["fixture_pins"]["manifest"],
                       bound_sha256=oracle["fixture_pins"]["bound_json"],
                       source_pins={n: {k: v[k] for k in noema_cnf.PIN_FIELDS} for n,v in oracle["source_pins"].items()},
                       source_artifacts={n: {"assertion": (ROOT / v["assertion_path"]).read_bytes(),
                                             "evidence": (ROOT / v["evidence_path"]).read_bytes(),
                                             "report": (FIXTURE / (n+"-report.json")).read_bytes()} for n,v in oracle["source_pins"].items()},
                       assertion_schema=resolution.ASSERTION_SCHEMA.read_bytes(), evidence_schema=resolution.EVIDENCE_SCHEMA.read_bytes(),
                       assertion_schema_sha256=oracle["source_schema_pins"]["assertion"], evidence_schema_sha256=oracle["source_schema_pins"]["evidence"])

    def run_replay(self, manifest=None, bound=None, **kw):
        return noema_cnf.verify_bound(self.manifest if manifest is None else manifest,
                                      self.bound if bound is None else bound, **dict(self.kw, **kw))

    def test_actual_native_outcomes_exact_and_no_process_or_files(self):
        native_verify = resolution.verify
        with patch("builtins.open", side_effect=AssertionError("no file access")), \
             patch("pathlib.Path.open", side_effect=AssertionError("no file access")), \
             patch("subprocess.Popen", side_effect=AssertionError("no process")), \
             patch("subprocess.run", side_effect=AssertionError("no process")), \
             patch.object(resolution, "verify", wraps=native_verify) as checked:
            result = self.run_replay()
        self.assertEqual(checked.call_count, 3)
        self.assertEqual([x["status"] for x in result["cases"]], ["ACCEPTED", "REJECTED", "INCONCLUSIVE"])
        self.assertEqual([(x["unsatisfiability_established"], x["satisfiability_established"]) for x in result["cases"]], [(True, False),(False, True),(False,False)])
        self.assertFalse(result["native_codec_validated"])
        self.assertFalse(result["producer_authenticated"])
        self.assertEqual(digest(encoded(result)+b"\n"), "eecc64daf955b12bc1206694782f3165b7dd9e375e840e0cf02eff09fe56cf7b")

    def test_every_projection_field_changed_with_repin_rejected(self):
        b0 = json.loads(self.bound)
        # Every literal field is independently compared, including nested witness.
        changed = {"claim_id": "wrong", "assertion_sha256": "0"*64, "evidence_sha256": "1"*64,
                   "report_sha256": "2"*64, "evidence_kind": "satisfying_assignment", "status": "REJECTED",
                   "reason": "unknown", "unsatisfiability_established": False, "satisfiability_established": True,
                   "verified_proof": {"conclusion_ref":"wrong", "empty_clause":[], "steps_checked":3},
                   "satisfying_assignment": {"assignment":{"x":False}, "satisfied_clause_count":1},
                   "source_clause_count": 0, "literal_operations": 0, "solver_completeness_claimed": True,
                   "scientific_truth_established": True, "producer_authenticated": True, "canonical_promotion_authorized": True}
        self.assertEqual(set(changed), set(noema_cnf.FIELDS))
        for field,value in changed.items():
            with self.subTest(field=field):
                b=copy.deepcopy(b0); self.assertNotEqual(b["entries"][0]["report"][field], value)
                b["entries"][0]["report"][field]=value; raw=encoded(b)
                with self.assertRaises(ValueError): self.run_replay(bound=raw,bound_sha256=digest(raw))

    def test_strict_carrier_and_attribution_preflight(self):
        b0=json.loads(self.bound)
        for label in ("actor","scope","source","order","missing","extra","duplicate","bool-int","float","negative-zero","duplicate-json","null-evidence"):
            with self.subTest(case=label):
                b=copy.deepcopy(b0);e=b["entries"][0]
                if label=="actor": e["attribution"]["actor"]="Other"
                elif label=="scope": e["attribution"]["scope"]["target"]="wrong"
                elif label=="source": e["attribution"]["evidence"][0]["url"]="https://example.org/other"
                elif label=="order": b["entries"].reverse()
                elif label=="missing": del e["report"]["reason"]
                elif label=="extra": e["report"]["unexpected"]=False
                elif label=="duplicate": b["entries"][1]=copy.deepcopy(e)
                elif label=="bool-int": e["report"]["source_clause_count"]=True
                elif label=="float": e["report"]["source_clause_count"]=4.0
                elif label=="null-evidence": e["report"]["evidence_sha256"]=None
                raw=encoded(b)
                if label=="negative-zero": raw=raw.replace(b'"literal_operations":',b'"literal_operations":-0,"bad":',1)
                if label=="duplicate-json": raw=raw.replace(b'"reason":',b'"reason":null,"reason":',1)
                with self.assertRaises(ValueError): self.run_replay(bound=raw,bound_sha256=digest(raw))

    def test_coordinated_forged_report_and_repin(self):
        m,b=json.loads(self.manifest),json.loads(self.bound); name=m["cases"][0]["claim_id"]
        a,p=copy.deepcopy(self.kw["source_artifacts"]),copy.deepcopy(self.kw["source_pins"])
        report=json.loads(a[name]["report"]); report["literal_operations"]+=1
        a[name]["report"]=encoded(report)+b"\n"; h=digest(a[name]["report"])
        p[name]["report_sha256"]=h;m["cases"][0]["report_sha256"]=h
        b["entries"][0]["report"]["report_sha256"]=h;b["entries"][0]["report"]["literal_operations"]=report["literal_operations"]
        mr=encoded(m);b["manifest_sha256"]=digest(mr);br=encoded(b)
        # Even a complete coordinated report/manifest/carrier/source-pin rehash cannot replace native mathematics.
        with self.assertRaises(ValueError): self.run_replay(mr,br,manifest_sha256=digest(mr),bound_sha256=digest(br),source_artifacts=a,source_pins=p)

    def test_missing_stale_or_wrong_schema_preflight_no_native(self):
        for delta in ({"manifest_sha256":"0"*64},{"bound_sha256":"0"*64},
                      {"assertion_schema_sha256":digest(b"{}"),"assertion_schema":b"{}"},
                      {"source_artifacts":{}},{"source_pins":{}}):
            with self.subTest(delta=delta),patch.object(resolution,"verify",side_effect=AssertionError("preflight")):
                with self.assertRaises(ValueError): self.run_replay(**delta)
        a=copy.deepcopy(self.kw["source_artifacts"]);a["invented-resolvent"]["evidence"]+=b" "
        with patch.object(resolution,"verify",side_effect=AssertionError("preflight")):
            with self.assertRaises(ValueError): self.run_replay(source_artifacts=a)
