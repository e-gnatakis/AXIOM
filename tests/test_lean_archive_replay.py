"""Offline-only preflight tests; real kernel executions are in Lean CI."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from lean_reports import report_for
from axiom.backends.lean import verify_lean_project
from axiom.lean_record import export_record


def sha(raw): return hashlib.sha256(raw).hexdigest()


class ArchivePreflightTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.work=Path(tmp.name)
        self.root=shutil.copytree(Path(__file__).parents[1]/"examples/lean-comparator",self.work/"fixture",
                                  ignore=shutil.ignore_patterns(".lake"))
    def evidence(self, config="comparator.json"):
        # Synthetic archival metadata ONLY: tests do not assert kernel acceptance.
        def launch(*args,stdout,**kwargs):
            settings=json.loads((self.root/config).read_bytes())
            stdout.write(json.dumps(report_for(settings)).encode())
            return type("Process",(),{"wait":lambda self,timeout:0})()
        with patch("axiom.backends.lean.platform.system",return_value="Linux"), \
             patch("axiom.backends.lean.os.geteuid",return_value=1000,create=True), \
             patch("axiom.backends.lean.shutil.which",return_value="/mock/lake"), \
             patch("axiom.backends.lean.subprocess.Popen",side_effect=launch):
            report=verify_lean_project(self.root,config_file=config)
        raw=json.dumps(report).encode()
        record=json.dumps(export_record(raw,self.root,"fixture",source_commit="a"*40)).encode()
        bindings=json.dumps({"fixture":{"statement_digest":report["comparator_config"]["challenge_source_sha256"],
                                         "config_sha256":[report["comparator_config"]["sha256"]]}}).encode()
        args=SimpleNamespace(project=self.root,record=self.work/"record.json",report=self.work/"report.json",
                             bindings=self.work/"bindings.json",record_sha256=sha(record),report_sha256=sha(raw),
                             bindings_sha256=sha(bindings),project_manifest_sha256=report["project_source_manifest_sha256"],
                             library_claim="fixture",source_commit="a"*40,expect_status="ACCEPTED",timeout_seconds=30,
                             lake_executable=self.work/"missing-lake")
        args.record.write_bytes(record);args.report.write_bytes(raw);args.bindings.write_bytes(bindings)
        return args
    def test_exact_snapshot_and_offline_only(self):
        from axiom.lean_archive_replay import prepare_archive
        args=self.evidence();target=self.work/"snapshot"
        with patch("subprocess.Popen",side_effect=AssertionError("must not execute backend during offline check")):
            archive,offline=prepare_archive(args,target)
        self.assertTrue(offline["consistent"]);self.assertFalse(offline["proofs_executed"])
        self.assertEqual(archive["status"],"ACCEPTED")
        self.assertEqual({p.relative_to(self.root):p.read_bytes() for p in self.root.rglob("*") if p.is_file()},
                         {p.relative_to(target):p.read_bytes() for p in target.rglob("*") if p.is_file()})
    def test_extra_symlink_and_changed_inputs_rejected_before_backend(self):
        from axiom.lean_archive_replay import prepare_archive
        args=self.evidence()
        extra=self.root/"not-pinned.txt";extra.write_text("extra")
        with self.assertRaises(ValueError):prepare_archive(args,self.work/"extra")
        extra.unlink();extra.symlink_to(self.root/"Solution.lean")
        with self.assertRaises(ValueError):prepare_archive(args,self.work/"symlink")
        extra.unlink();(self.root/"Solution.lean").write_text("-- changed")
        with self.assertRaises(ValueError):prepare_archive(args,self.work/"changed")
    def test_wrong_pins_and_disallowed_config(self):
        from axiom.lean_archive_replay import prepare_archive
        args=self.evidence()
        for key in ("record_sha256","report_sha256","bindings_sha256","project_manifest_sha256"):
            bad=SimpleNamespace(**vars(args));setattr(bad,key,"0"*64)
            with self.assertRaises(ValueError):prepare_archive(bad,self.work/key)
        cfg=self.root/"lakefile.toml";cfg.write_text(cfg.read_text()+"\n[[require]]\nname = \"external\"\ngit = \"https://example.invalid/repo\"\n")
        # Even recomputed archival metadata is not allowed to introduce a dependency.
        args=self.evidence()
        with self.assertRaises(ValueError):prepare_archive(args,self.work/"dependency")
    def test_reviewed_dependency_free_manifest_versions_only(self):
        from axiom.lean_archive_replay import prepare_archive
        lock=self.root/"lake-manifest.json"
        source=json.loads(lock.read_bytes())
        for version in ("1.2.0","1.3.0"):
            lock.write_text(json.dumps({**source,"version":version}))
            args=self.evidence()
            _,offline=prepare_archive(args,self.work/("manifest-"+version))
            self.assertTrue(offline["consistent"]);self.assertFalse(offline["proofs_executed"])
        for i,update in enumerate(({"version":"1.4.0"},{"packages":[{"type":"path","dir":"other","copy":True}]},
                       {"fixedToolchain":True},{"unknown":True})):
            lock.write_text(json.dumps({**source,"version":"1.3.0",**update}))
            args=self.evidence()
            with self.assertRaises(ValueError):prepare_archive(args,self.work/f"invalid-manifest-{i}")

    def test_failure_diagnostic_is_bounded_and_redacted(self):
        from axiom.lean_archive_replay import inconclusive_diagnostic
        report={"error":"backend failed","exit_code":2,"stderr":str(self.work)+"/private token=PRIVATE https://example.invalid/long?secret=hidden",
                "comparator_report":{"report":{"resolve_dependencies":{"judgement":"failure","message":"cannot mount"},"build_challenge":{"judgement":"skipped"}}}}
        diagnostic=inconclusive_diagnostic(report,self.work)
        self.assertIn("cannot mount",diagnostic)
        self.assertIn("failure",diagnostic)
        self.assertNotIn("PRIVATE",diagnostic)
        self.assertNotIn(str(self.work),diagnostic)
        self.assertNotIn("example.invalid",diagnostic)
        self.assertLessEqual(len(diagnostic),6500)

    def test_worker_import_path_not_inherited_from_ambient_environment(self):
        from axiom.lean_archive_replay import trusted_worker_pythonpath
        from axiom import lean_archive_replay
        with patch.dict(os.environ, {"PYTHONPATH":"/not-reviewed/ambient"}, clear=False):
            paths=trusted_worker_pythonpath().split(os.pathsep)
        self.assertIn(str(Path(lean_archive_replay.__file__).resolve().parent.parent),paths)
        self.assertNotIn("/not-reviewed/ambient",paths)
        self.assertTrue(all(Path(path).is_absolute() and Path(path).exists() for path in paths))

    def test_outer_network_failure_does_not_fall_back(self):
        from axiom.lean_archive_replay import run_isolated
        args=self.evidence();project=self.work/"project";project.mkdir()
        bin_dir=self.work/"bin";bin_dir.mkdir()
        for name in ("lake","lean"):
            exe=bin_dir/name;exe.write_text("not executed");exe.chmod(0o700)
        args.lake_executable=bin_dir/"lake"
        def fail(*argv,stdout,stderr,**kwargs):
            command=argv[0]
            self.assertIn("--unshare-net",command)
            self.assertIn("--clearenv",command)
            self.assertIn("--ro-bind",command)
            stderr.write(b"network namespace unavailable")
            return type("Process",(),{"wait":lambda self,timeout:1})()
        with patch("axiom.lean_archive_replay.shutil.which",return_value="/mock/bwrap"), \
                patch("axiom.lean_archive_replay.os.geteuid",return_value=1000), \
                patch("axiom.lean_archive_replay.subprocess.Popen",side_effect=fail) as launch:
            with self.assertRaisesRegex(ValueError,"INCONCLUSIVE"):
                run_isolated(args,project,"comparator.json")
            self.assertEqual(launch.call_count,1)  # never retry without outer isolation

    def test_missing_toolchain_is_unavailable_not_acceptance(self):
        from axiom.lean_archive_replay import prepare_archive, run_isolated
        args=self.evidence();target=self.work/"snapshot";archive,_=prepare_archive(args,target)
        with self.assertRaisesRegex(ValueError,"INCONCLUSIVE"):
            run_isolated(args,target,archive["comparator_config"]["path"])
