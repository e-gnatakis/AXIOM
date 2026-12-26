"""Static integrity checks for a historical, target-specific build observation."""
import hashlib
import json
from pathlib import Path
import unittest
from urllib.parse import urlparse

ROOT=Path(__file__).resolve().parents[1]
P=ROOT/"release/cpython312-linux-x86_64"
SHA="32beeb11b554f1bf2c3b482f9f69eb96500bf587874e0888ee3b4766e929efa4"

class PrivateBuildObservationTests(unittest.TestCase):
    def setUp(self):
        raw=(P/"observation.json").read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),SHA)
        self.doc=json.loads(raw)
        self.assertEqual(raw,(json.dumps(self.doc,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())
    def test_exact_lock_files_and_scope(self):
        expected={"builder.txt":{"pip","setuptools","wheel","packaging"},
                  "receiver-base.txt":{"pip","attrs","jsonschema","jsonschema-specifications",
                                       "referencing","rpds-py","typing-extensions"},
                  "receiver-z3.txt":{"pip","attrs","jsonschema","jsonschema-specifications",
                                     "referencing","rpds-py","typing-extensions","z3-solver"}}
        wheels={w["name"]:w for w in self.doc["wheels"]}
        self.assertEqual(len(wheels),11)
        for group,names in expected.items():
            raw=(P/group).read_bytes()
            info=self.doc["lock_files"][group]
            self.assertEqual(hashlib.sha256(raw).hexdigest(),info["sha256"])
            self.assertEqual(info["installed_in_observation"],group!="receiver-z3.txt")
            lines=raw.decode("ascii").splitlines()
            self.assertEqual(len(lines),len(names))
            self.assertEqual(set(lines),{f"{n}=={wheels[n]['version']} --hash=sha256:{wheels[n]['sha256']}" for n in names})
        for w in wheels.values():
            self.assertRegex(w["sha256"],r"^[a-f0-9]{64}$")
            self.assertRegex(w["metadata_sha256"],r"^[a-f0-9]{64}$")
            url=urlparse(w["url"])
            self.assertEqual((url.scheme,url.netloc),("https","files.pythonhosted.org"))
            self.assertEqual(url.path.split("/")[-1],w["filename"])
            self.assertTrue(w["actual_download_hash_verified"])
            self.assertGreater(w["bytes"],0)
        self.assertEqual(wheels["rpds-py"]["requires_python"],">=3.12")
    def test_observed_targets_and_nonrelease_boundary(self):
        d=self.doc
        self.assertEqual(d["environment"]["python"],"CPython 3.12.16")
        self.assertEqual(d["environment"]["machine"],"x86_64")
        self.assertEqual(d["observed_build"]["raw_file_cmp"],"IDENTICAL")
        self.assertEqual(len(d["observed_build"]["builds"]),2)
        for row in d["observed_build"]["builds"]:
            self.assertEqual(row["sha256"],"719ec5fa34dbc568a2dcc279696d711cc30150eb4b5fe23c877acbde4228784b")
            self.assertEqual((row["bytes"],row["exit_code"],row["pip_check"]),(247705,0,"PASS"))
        receiver=d["observed_receiver"]
        self.assertEqual((receiver["receipt_result"],receiver["executed"],receiver["not_run"],receiver["exit_code"]),
                         ("CONSISTENT",3,0,0))
        self.assertFalse(receiver["z3_installed"])
        self.assertFalse(receiver["z3_executed"])
        for flag in ("cross_environment_reproducibility_established","full_supply_chain_audit",
                     "all_supported_versions_verified","full_license_inventory","project_license_assigned",
                     "published_release","retained_public_wheel"):
            self.assertFalse(d["scope"][flag])
        self.assertTrue(d["scope"]["temporary_private_workspace_removed"])

if __name__=="__main__":
    unittest.main()
