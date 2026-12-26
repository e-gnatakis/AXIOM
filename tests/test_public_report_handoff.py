"""Offline regression tests for the fixed public report handoff demonstration."""
import copy
import hashlib
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
DEMO_DIR = ROOT / "research/public-report-handoff"
REPORT_DIR = ROOT / "research/atg-alpoge-n0-bridge"


class PublicReportHandoffTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("public_report_handoff", DEMO_DIR / "public_report_handoff.py")
        cls.demo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.demo)
        cls.raw = (REPORT_DIR / "report.json").read_bytes()
        # Use wholly synthetic scope prose in unit tests. Only the two scope
        # hash constants are temporarily patched in this test-local module.
        # The complete demo checks genuine pinned stdout and genuine scope hashes.
        consumer_scope = "Synthetic consumer scope for a unit fixture."
        provider_scope = "Synthetic provider scope for a unit fixture."
        scope_pins = mock.patch.multiple(
            cls.demo,
            CONSUMER_SCOPE_SHA=hashlib.sha256(consumer_scope.encode("utf-8")).hexdigest(),
            PROVIDER_SCOPE_SHA=hashlib.sha256(provider_scope.encode("utf-8")).hexdigest(),
        )
        scope_pins.start()
        cls.addClassCleanup(scope_pins.stop)
        cls.ref = {
            "match_status": "EXACT_REFERENCE_MATCH",
            "artifact_sha256": cls.demo.REPORT_SHA,
            "source_url": cls.demo.REPORT_URL,
            "declared_reference": {
                "candidate_id": "alpoge-n0-planar-distortion-01",
                "candidate_sha256": "8fd5d38ed7894509909be9835173592917d5a802f040fa2c07167a7e5a0b43df",
                "evidence_id": "ev-alpoge-n0-distortion-predecessor-report",
                "evidence_type": "research_artifact",
                "recorded_scope": consumer_scope,
                "role": "declared_evidence",
                "review_status": "UNREVIEWED",
                "calculation_status": "NOT_PERFORMED",
            },
            "archived_reports": [{
                "candidate_id": "alpoge-n0-planar-obstruction-01",
                "candidate_sha256": "d43cf5c79beb2059782c4d7365b6d8a73b84b87c2dba871ea69da634fb366534",
                "evidence_id": "ev-alpoge-n0-axiom-report",
                "role": "archived_report",
                "review_status": "UNREVIEWED",
                "calculation_status": "NOT_PERFORMED",
                "status": "ARCHIVED_SCOPED_RESULT",
                "replayed_by_view": False,
                "recorded_scope": provider_scope,
            }],
        }

    def actual_native_replay(self):
        return subprocess.run(
            [sys.executable, "-B", str(REPORT_DIR / "replay.py"), "--source-metadata",
             str(REPORT_DIR / "source-metadata.json")],
            cwd=ROOT, env={**os.environ, "PYTHONPATH": str(ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1"},
            check=True, timeout=60, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout

    def unexpected_replay(self):
        self.fail("refused preflight launched native replay")

    def test_exact_native_replay_matches_expected_scope(self):
        result = self.demo.run_case(self.ref, self.raw, self.raw, self.actual_native_replay)
        self.assertEqual(result["decision"], "PINNED_REPORT_REPLAY_MATCH")
        self.assertTrue(result["native_replay_started"])
        self.assertEqual(result["report_sha256"], self.demo.REPORT_SHA)
        self.assertEqual(result["native_scope"], "exact rational matrix rank only")
        self.assertEqual(result["native_results"], [["ACCEPTED", 4], ["REJECTED", 4],
                                                     ["ACCEPTED", 2], ["ACCEPTED", 4]])
        self.assertEqual(result["library_recorded_scope"], self.ref["archived_reports"][0]["recorded_scope"])
        for flag in ("source_identity_authenticated", "scientific_truth_established",
                     "canonical_promotion_authorized", "lean_comparator_executed"):
            self.assertFalse(result[flag])

    def test_all_five_controls_refuse_before_native_replay(self):
        cases = [
            ("sha", {"artifact_sha256": "0"*64}, self.raw, self.raw, "DECLARED_SHA_MISMATCH"),
            ("url", {"source_url": self.demo.REPORT_URL.replace("github.com", "example.invalid")}, self.raw, self.raw, "URL_MISMATCH"),
            ("version_same_bytes", {"source_url": self.demo.REPORT_URL.replace(self.demo.REPORT_COMMIT, self.demo.AXIOM_HEAD)}, self.raw, self.raw, "REPORT_VERSION_MISMATCH"),
            ("source_bytes", {}, self.raw+b" ", self.raw, "SOURCE_BYTES_MISMATCH"),
            ("archive_bytes", {}, self.raw, self.raw+b" ", "ARCHIVE_BYTES_MISMATCH"),
        ]
        for name, changes, raw, archived, reason in cases:
            with self.subTest(name=name):
                self.assertEqual(self.demo.run_case({**self.ref, **changes}, raw, archived, self.unexpected_replay),
                                 {"decision": "REFUSED", "reason": reason, "native_replay_started": False})

    def test_aliases_and_roles_do_not_fall_through(self):
        for suffix in ("?alt=1", "#L1", "/"):
            with self.subTest(suffix=suffix):
                ref = {**self.ref, "source_url": self.demo.REPORT_URL+suffix}
                result = self.demo.run_case(ref, self.raw, self.raw, self.unexpected_replay)
                self.assertEqual(result["reason"], "URL_MISMATCH")
        for field in ("consumer", "ambiguous", "archive", "review"):
            ref = copy.deepcopy(self.ref)
            if field == "consumer":
                ref["declared_reference"]["candidate_id"] = "wrong"
            elif field == "ambiguous":
                ref["match_status"] = "AMBIGUOUS_REFERENCE_MATCH"
            elif field == "archive":
                ref["archived_reports"].append(ref["archived_reports"][0])
            else:
                ref["archived_reports"][0]["review_status"] = "REVIEWED"
            result = self.demo.run_case(ref, self.raw, self.raw, self.unexpected_replay)
            self.assertEqual(result["decision"], "REFUSED")
            self.assertFalse(result["native_replay_started"])

    def test_scope_and_candidate_digest_changes_refuse_before_native_replay(self):
        for role, field, reason in [
            ("consumer", "recorded_scope", "CONSUMER_SCOPE_PIN_MISMATCH"),
            ("provider", "recorded_scope", "PROVIDER_SCOPE_PIN_MISMATCH"),
            ("consumer", "candidate_sha256", "CONSUMER_CANDIDATE_PIN_MISMATCH"),
            ("provider", "candidate_sha256", "PROVIDER_CANDIDATE_PIN_MISMATCH"),
        ]:
            with self.subTest(role=role, field=field):
                ref = copy.deepcopy(self.ref)
                target = ref["declared_reference"] if role == "consumer" else ref["archived_reports"][0]
                target[field] = "forged authority and proof" if field == "recorded_scope" else "0"*64
                result = self.demo.run_case(ref, self.raw, self.raw, self.unexpected_replay)
                self.assertEqual(result, {"decision": "REFUSED", "reason": reason, "native_replay_started": False})

    def test_malformed_reference_and_attached_authority_refuse_before_replay(self):
        variants = [None, [], {}, {"source_url": None}]
        for role in ("reference", "consumer", "provider"):
            ref = copy.deepcopy(self.ref)
            target = ref if role == "reference" else (ref["declared_reference"] if role == "consumer" else ref["archived_reports"][0])
            target["canonical_promotion_authorized"] = True
            variants.append(ref)
        variants.extend([dict(self.ref, declared_reference=None),
                         dict(self.ref, archived_reports=[None]),
                         dict(self.ref, archived_reports={}),
                         dict(self.ref, archived_reports=[{}]),
                         dict(self.ref, source_url="https://[")])
        for ref in variants:
            with self.subTest(ref=ref):
                result = self.demo.run_case(ref, self.raw, self.raw, self.unexpected_replay)
                self.assertEqual(result["decision"], "REFUSED")
                self.assertFalse(result["native_replay_started"])

    def test_resolver_authority_requires_literal_false_in_all_flags(self):
        view = {
            "format": "LIBRARY-CANDIDATE-REPORT-REFERENCES/0.1",
            "manifest_sha256": self.demo.CATALOG_SHA, "status": "MATCHES_PRESENT",
            "selected_candidate": {k: self.ref["declared_reference"][k] for k in self.demo.ROLE_KEYS},
            "incoming_report_references": [], "outgoing_declared_evidence": [self.ref],
            "limitations": [],
            **{flag: False for flag in self.demo.AUTHORITY_FLAGS},
        }
        self.assertEqual(self.demo.validate_resolver_result(view), self.ref)
        for flag in self.demo.AUTHORITY_FLAGS:
            for forged in (True, 0, None):
                with self.subTest(flag=flag, forged=forged):
                    with self.assertRaisesRegex(ValueError, "RESOLVER_AUTHORITY_FLAG_MISMATCH"):
                        self.demo.validate_resolver_result({**view, flag: forged})
        with self.assertRaisesRegex(ValueError, "RESOLVER_SHAPE_MISMATCH"):
            self.demo.validate_resolver_result({**view, "canonical_authority": True})
        for altered in (None, [], [None], [{}]):
            with self.subTest(altered=altered), self.assertRaises(ValueError):
                self.demo.validate_resolver_result({**view, "outgoing_declared_evidence": altered})

    def test_resolver_raw_bytes_require_exact_length_and_hash_before_parse(self):
        # The complete stdout is deliberately not vendored. The full demo checks
        # the positive known 3832-byte pin; both differing-length and same-length
        # forged bytes must refuse without attempting JSON parsing.
        with mock.patch.object(self.demo.json, "loads", side_effect=AssertionError("parsed before pin")):
            for raw in (b"{}", b"x"*self.demo.RESOLVER_STDOUT_LEN, None):
                with self.subTest(raw_type=type(raw).__name__), self.assertRaisesRegex(ValueError, "RESOLVER_STDOUT_PIN_MISMATCH"):
                    self.demo.resolve_pinned_stdout(raw)

    def test_post_preflight_replay_must_return_exact_report_bytes(self):
        with self.assertRaisesRegex(ValueError, "NATIVE_REPLAY_BYTES_MISMATCH"):
            self.demo.run_case(self.ref, self.raw, self.raw, lambda: self.raw+b" ")

    def test_wrong_checkout_version_refuses(self):
        with self.assertRaisesRegex(ValueError, "CHECKOUT_VERSION_MISMATCH"):
            self.demo.checkout(ROOT, "0"*40)


if __name__ == "__main__":
    unittest.main()
