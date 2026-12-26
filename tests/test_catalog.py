"""Actual discovery/doctor contract; wheel CI exercises installed metadata."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from axiom.exact import digest
from axiom.catalog import (
    CATALOG, SCHEMAS, SMOKE, SMOKES, catalog, doctor, inspect_artifact, installation, smoke,
)

class CatalogTests(unittest.TestCase):
    def metadata(self):
        return SimpleNamespace(version="0.1.0",entry_points=[
            SimpleNamespace(name=p["command"],value=p["entrypoint"],group="console_scripts")
            for p in catalog()["profiles"]])

    def test_inventory_exact_schema_and_metadata(self):
        data=catalog()
        self.assertEqual(len(data["profiles"]),len({p["command"] for p in data["profiles"]}))
        self.assertEqual(len(data["artifacts"]),len({a["format"] for a in data["artifacts"]}))
        self.assertEqual({a["schema"] for a in data["artifacts"] if a["schema"]},
                         {p.name for p in SCHEMAS.glob("*.json")})
        commands={p["command"] for p in data["profiles"]}
        for a in data["artifacts"]:
            self.assertTrue(set(a["candidate_commands"])<=commands)
        with patch("axiom.catalog.metadata.distribution",return_value=self.metadata()):
            installed=installation(data)
        self.assertTrue(installed["installation_metadata_matches"])
        self.assertEqual(len(installed["entrypoints"]),40)
        self.assertEqual(len(installed["schemas"]),51)
        self.assertTrue(all(x["status"]=="SCHEMA_PRESENT" for x in installed["schemas"]))
        # The catalog also agrees with the actual wheel script declarations in the source tree.
        # TOML is only read in development (3.10 lacks tomllib).
        if sys.version_info >= (3,11):
            import tomllib
            root=Path(__file__).resolve().parents[1]
            scripts=tomllib.loads((root/"pyproject.toml").read_text())["project"]["scripts"]
            self.assertEqual({p["command"]:p["entrypoint"] for p in data["profiles"]},scripts)

    def test_inspection_is_identification_not_validation(self):
        source=SMOKE/"finite-accepted.json"
        report=inspect_artifact(source,digest(source.read_bytes()))
        self.assertEqual(report["status"],"IDENTIFIED_FORMAT_ONLY")
        self.assertEqual(report["declared_format"],"AXIOM-FINITE-ASSERTION/0.1")
        self.assertIn("axiom-finite-check",[p["command"] for p in report["candidate_profiles"]])
        self.assertFalse(report["schema_validation_performed"])
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"artifact.json"
            # Malformed for that schema, and a declared path must not be followed.
            p.write_text('{"format":"AXIOM-FINITE-ASSERTION/0.1","artifact":"/nonexistent/path","variables":null}')
            got=inspect_artifact(p,digest(p.read_bytes()))
            self.assertFalse(got["schema_validation_performed"])
            self.assertFalse(got["artifact_files_followed"])
            self.assertFalse(got["backend_executed"])
            self.assertFalse(got["execution_authorized"])
            for bad in (b'{"format":"AXIOM-FINITE-ASSERTION/9.9"}',b'{"format":true}',b'[]',
                        b'{"format":"AXIOM-FINITE-ASSERTION/0.1","format":"AXIOM-CLAIM-BUNDLE/0.1"}',
                        b'{"format":"AXIOM-FINITE-ASSERTION/0.1","value":NaN}',b'x'*(1024*1024+1)):
                p.write_bytes(bad)
                with self.assertRaises((ValueError,TypeError)):
                    inspect_artifact(p,digest(bad))
            p.write_bytes(source.read_bytes())
            with self.assertRaises(ValueError):
                inspect_artifact(p,"0"*64)
            link=Path(tmp)/"symlink.json"
            link.symlink_to(p)
            with self.assertRaises(ValueError):
                inspect_artifact(link,digest(p.read_bytes()))

    def test_doctor_actual_base_smokes_and_metadata_failure(self):
        optional={"status":"NOT_INSTALLED","version":None}
        with patch("axiom.catalog.metadata.distribution",return_value=self.metadata()), \
             patch("axiom.catalog.z3_status",return_value=optional):
            result=doctor(True)
        self.assertEqual(result["status"],"LOCAL_CHECKS_PASSED")
        rows=result["smoke_results"]
        self.assertEqual(sum(r["status"]=="PASSED" for r in rows),13)
        self.assertEqual(rows[-1]["status"],"NOT_RUN_OPTIONAL_UNAVAILABLE")
        self.assertEqual(result["optional_backends"]["Lean"]["status"],"NOT_EXECUTED")
        self.assertFalse(result["all_profiles_executed"])
        self.assertFalse(result["production_readiness_established"])
        bad=self.metadata();bad.entry_points.pop()
        with patch("axiom.catalog.metadata.distribution",return_value=bad), \
             patch("axiom.catalog.smoke",side_effect=AssertionError("must not execute broken inventory")), \
             patch("axiom.catalog.z3_status",return_value=optional):
            result=doctor(True)
        self.assertEqual(result["status"],"LOCAL_CHECKS_FAILED")
        self.assertFalse(result["smoke_executed"])

    def test_failed_native_check_is_not_success(self):
        with patch("axiom.catalog.run_fixed",side_effect=ValueError("native CLI unexpected exit 2")):
            rows=smoke({"status":"NOT_INSTALLED","version":None})
        self.assertEqual(sum(r["status"]=="FAILED" for r in rows),13)
        self.assertTrue(all(r["actual_outcome"] is None for r in rows))
        with patch("axiom.catalog.metadata.distribution",return_value=self.metadata()), \
             patch("axiom.catalog.smoke",return_value=rows), \
             patch("axiom.catalog.z3_status",return_value={"status":"NOT_INSTALLED","version":None}):
            self.assertEqual(doctor(True)["status"],"LOCAL_CHECKS_FAILED")

    def test_cli_profiles_and_pinned_inspect(self):
        cmd=[sys.executable,"-m","axiom.catalog"]
        got=subprocess.run(cmd+["profiles","--json"],capture_output=True,check=True)
        self.assertEqual(json.loads(got.stdout),catalog())
        source=SMOKE/"finite-accepted.json"
        args=["inspect",str(source),"--input-sha256"]
        result=subprocess.run(cmd+args+[digest(source.read_bytes())],capture_output=True,check=True)
        self.assertFalse(json.loads(result.stdout)["backend_executed"])
        failure=subprocess.run(cmd+args+["0"*64],capture_output=True)
        self.assertEqual(failure.returncode,2)
        self.assertEqual(failure.stdout,b"")
