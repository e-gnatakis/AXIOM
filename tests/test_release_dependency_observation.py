"""Static scoped inventory consistency; no dependency resolver or process."""
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "release/dependency-observation-0.1.json"


class DependencyObservationTest(unittest.TestCase):
    def setUp(self):
        self.raw = MANIFEST.read_bytes()
        self.doc = json.loads(self.raw)

    def test_exact_declaration_and_canonical_encoding(self):
        self.assertEqual(self.raw, (json.dumps(self.doc, sort_keys=True, indent=2, ensure_ascii=True) + "\n").encode())
        # Keep the exact historical observation unchanged. Reverse only the
        # reviewed build-tool floor and the explicitly added CLI entry point.
        # The historical observation is not a new dependency resolution.
        self.assertEqual(hashlib.sha256(self.raw).hexdigest(), "5bd2e95de01a22f23c614573ac9a269ee85877286fd0dcb7d94793b97e5285c9")
        current = (ROOT / "pyproject.toml").read_bytes()
        before, after = b'"setuptools>=69"', b'"setuptools>=84.1.0"'
        self.assertEqual(current.count(after), 1)
        self.assertNotIn(before, current)
        carcara_entry = b'axiom-carcara-plan = "axiom.carcara_plan:main"\n'
        self.assertEqual(current.count(carcara_entry), 1)
        historical = current.replace(after, before, 1).replace(carcara_entry, b"", 1)
        self.assertEqual(self.doc["pyproject_sha256"], hashlib.sha256(historical).hexdigest())
        self.assertEqual(self.doc["project"], {"name": "axiom-verification", "requires-python": ">=3.10", "version": "0.1.0"})
        self.assertEqual(self.doc["declared_roots"], {"base": ["jsonschema>=4.23,<5"], "optional-z3": ["z3-solver>=4.13,<5"], "build": ["setuptools>=69", "wheel"]})

    def test_exact_reachable_members_and_metadata_edges(self):
        loc = self.doc["local_observation"]
        self.assertEqual(loc["environment"]["python_full_version"], "3.12.16")
        expected = {"base": ({"jsonschema"}, {"attrs", "jsonschema-specifications", "referencing", "rpds-py", "typing-extensions"}), "optional-z3": ({"z3-solver"}, set()), "build": ({"setuptools", "wheel"}, {"packaging"})}
        union = set()
        for group, (direct, transitive) in expected.items():
            record = loc["groups"][group]
            self.assertEqual(set(record["direct"]), direct)
            self.assertEqual(set(record["transitive"]), transitive)
            self.assertFalse(direct & transitive)
            union |= direct | transitive
            edges = record["edges"]
            self.assertEqual(len(edges), len({(e["from"], e["to"], e["requires_dist"]) for e in edges}))
            self.assertEqual({e["to"] for e in edges if e["from"] == "project"}, direct)
            self.assertEqual({e["requires_dist"] for e in edges if e["from"] == "project"}, set(self.doc["declared_roots"][group]))
            reached = {"project"}
            while True:
                expanded = reached | {e["to"] for e in edges if e["from"] in reached}
                if expanded == reached:
                    break
                reached = expanded
            self.assertEqual(reached - {"project"}, direct | transitive)
            for name in direct | transitive:
                dist = loc["distributions"][name]
                self.assertEqual({e["requires_dist"] for e in edges if e["from"] == name}, set(dist["active_requires_dist"]))
                self.assertFalse(set(dist["active_requires_dist"]) & set(dist["inactive_requires_dist"]))
                self.assertRegex(dist["metadata_text_utf8_sha256"], r"^[a-f0-9]{64}$")
                self.assertNotEqual(dist["version"], "")
        self.assertEqual(union, set(loc["distributions"]))
        self.assertEqual(len(union), 10)
        self.assertEqual(loc["distributions"]["rpds-py"]["requires_python"], ">=3.11")

    def test_separate_observations_and_unestablished_gates(self):
        ci = self.doc["ci_observations"]
        self.assertEqual(ci["run_id"], 51904493368)
        base, extra = ci["base"]["versions"], ci["optional-z3"]["versions"]
        self.assertEqual({k: v for k, v in extra.items() if k != "z3-solver"}, base)
        self.assertEqual(set(extra) - set(base), {"z3-solver"})
        self.assertEqual(set(base) - {"axiom-verification"}, set(self.doc["local_observation"]["groups"]["base"]["direct"] + self.doc["local_observation"]["groups"]["base"]["transitive"]))
        local = self.doc["local_observation"]["distributions"]
        self.assertEqual(base["rpds-py"], "2026.12.2")
        self.assertEqual(local["rpds-py"]["version"], "2026.6.3")
        for name in set(base) - {"axiom-verification", "rpds-py"}:
            self.assertEqual(base[name], local[name]["version"])
        self.assertEqual(extra["z3-solver"], local["z3-solver"]["version"])
        self.assertEqual(set(self.doc["limits"]), {"dependency_lock", "artifact_hashes_verified", "license_rights_verified", "source_identity_verified", "vulnerability_scan_performed", "compatibility_matrix_verified", "build_isolation_resolved_versions_observed", "standard_sbom_conformance"})
        self.assertTrue(all(v is False for v in self.doc["limits"].values()))
