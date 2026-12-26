"""Pinned N0 replay, native rank and independent scope controls."""
import importlib.util
import json
from hashlib import sha256
from pathlib import Path
import unittest

CASE=Path(__file__).resolve().parents[1]/"research/atg-alpoge-n0-bridge"
SOURCE_PIN="d4eba295237093cb6f0906f641e81fa35f29082a9529d2b15be447c56743f34c"
REPORT_PIN="4950e201dd7ba93a5f64ce119da602c6af7d998ee5d6536d909a1318c8670983"

class AlpogeN0Tests(unittest.TestCase):
    def setUp(self):
        spec=importlib.util.spec_from_file_location("atg_alpoge_n0",CASE/"replay.py")
        self.module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.module)
        self.raw=(CASE/"source-metadata.json").read_bytes()
        self.report=(CASE/"report.json").read_bytes()

    def test_exact_native_and_finite_replay(self):
        self.assertEqual(sha256(self.raw).hexdigest(),SOURCE_PIN)
        self.assertEqual(sha256(self.report).hexdigest(),REPORT_PIN)
        atg=json.loads(self.raw)["atg_source"]
        self.assertEqual(atg["commit"],"2c4c41bc28c6b9ea621a8ca587988cfff55c269c")
        self.assertEqual(atg["git_blob"],"0a77d073455e0aad605714aed0fc009598b633a6")
        self.assertIn(atg["commit"],atg["url"])
        self.assertTrue(atg["url"].endswith("#L125-L193"))
        result=self.module.replay(self.raw)
        self.assertEqual((json.dumps(result,sort_keys=True,indent=2)+"\n").encode(),self.report)
        self.assertEqual([(x["status"],x["verified_rank"]) for x in result["native"]],
                         [("ACCEPTED",4),("REJECTED",4),("ACCEPTED",2),("ACCEPTED",4)])
        self.assertTrue(all(x["tampered_status"]==x["missing_status"]=="INCONCLUSIVE" for x in result["native"]))
        self.assertEqual(result["shell_count"],12)
        self.assertEqual(result["enumerated_pairs"],225)
        self.assertEqual(result["min_nonzero_squared_norm"],3)
        for flag in ("source_bytes_rechecked","source_authenticated","rh_grh_verified","full_atg_verified",
                     "physics_derived","canonical_promotion_authorized"):
            self.assertIs(result[flag],False)

    def test_independent_distance_and_dimension(self):
        r=json.loads(self.report)
        # Standard complex embedding, twice-real Gram obtained by polarization.
        D=r["distance_squared"]
        self.assertEqual(D,[[0,3,18,3,18],[3,0,18,3,31],[18,18,0,8,18],
                            [3,3,8,0,18],[18,31,18,18,0]])
        self.assertEqual(r["gram2"],[[D[0][i]+D[0][j]-D[i][j] for j in range(1,5)] for i in range(1,5)])
        self.assertEqual(r["leading_principal_minors"],[6,207,138,529])
        self.assertEqual(r["failed_initial_min2_witness_q"],3)
        self.assertEqual(len(r["nonzero_direction_determinants"]),15)
        self.assertTrue(all(any(v) for v in r["nonzero_direction_determinants"]))
        self.assertEqual(r["frame_images"],[[[9,0],[0,0]],[[0,9],[0,0]],[[0,0],[9,0]],[[0,0],[0,9]]])

    def test_metadata_tamper(self):
        with self.assertRaisesRegex(ValueError,"metadata pin mismatch"):
            self.module.replay(self.raw+b" ")

