import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from axiom.exact import digest, encoded
from axiom.exact_cli import FORMAT, execute, parse_rows, recheck


def payload(rows):
    return encoded({"format": FORMAT, "rows": [
        {"key": key, "hex": value} for key, value in rows]})


class ExactCliTests(unittest.TestCase):
    def setUp(self):
        self.left = payload([("a", "0000"), ("b", "80")])
        self.same = payload([("b", "80"), ("a", "0000")])
        self.other = payload([("a", "0000"), ("b", "00")])
        self.options = dict(expected_count=2, statement=b"Exact sample agrees.",
                            claim_id="fixture", source_commit="a" * 40)

    def test_round_trip_accept_and_reject(self):
        for candidate, status in ((self.same, "ACCEPTED"), (self.other, "REJECTED")):
            with self.subTest(status=status):
                record, report = execute(self.left, candidate, **self.options)
                result = recheck(encoded(record), report, self.left, candidate,
                                 expect_status=status, report_sha256=digest(report),
                                 **self.options)
                self.assertEqual(result["recorded_status"], status)
                self.assertTrue(result["comparison_recomputed"])
                self.assertFalse(result["truth_established"])
                self.assertFalse(result["producer_authenticated"])

    def test_reject_ambiguous_or_malformed_json(self):
        invalid = (
            b'{"format":"AXIOM-KEYED-BYTES/0.1","format":"AXIOM-KEYED-BYTES/0.1","rows":[]}',
            b'{"format":"AXIOM-KEYED-BYTES/0.1","rows":[{"key":"a","key":"b","hex":"00"}]}',
            b'{"format":"AXIOM-KEYED-BYTES/0.1","rows":[{"key":"a","hex":NaN}]}',
            b'{"format":"AXIOM-KEYED-BYTES/0.1","rows":[{"key":"\\ud800","hex":"00"}]}',
            payload([("a", "00"), ("a", "ff")]), payload([(" ", "00")]),
            payload([("a", "FF")]), payload([("a", "0")]),
            payload([("a", "")]), payload([("a", "01 02")]),
            payload([("a", False)]), b'{"format":"future","rows":[]}',
        )
        for raw in invalid:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse_rows(raw)

    def test_alignment_and_expected_count(self):
        for candidate in (payload([("a", "00")]), payload([("x", "0000"), ("b", "80")])):
            with self.assertRaises(ValueError):
                execute(self.left, candidate, **self.options)
        with self.assertRaises(ValueError):
            execute(self.left, self.same, **dict(self.options, expected_count=1))

    def test_raw_input_statement_pin_and_report_bytes(self):
        record, report = execute(self.left, self.same, **self.options)
        for ref, cand, rep, overrides in (
            (self.left + b"\n", self.same, report, {}),
            (self.left, self.other, report, {}),
            (self.left, self.same, report + b"\n", {}),
            (self.left, self.same, report, {"statement": b"Changed statement."}),
            (self.left, self.same, report, {"claim_id": "wrong"}),
            (self.left, self.same, report, {"source_commit": None}),
            (self.left, self.same, report, {"report_sha256": "0"*64}),
            (self.left, self.same, report, {"expect_status": "REJECTED"}),
        ):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                recheck(encoded(record), rep, ref, cand, **dict(self.options, **overrides))

    def test_coordinated_forgery_does_not_pass_semantic_recheck(self):
        record, report = execute(self.left, self.other, **self.options)
        forged = dict(json.loads(report), status="ACCEPTED", matched=2, mismatched=0,
                      first_difference=None)
        fake_report = encoded(forged)
        record["verification"]["status"] = "ACCEPTED"
        record["verification"]["report"]["sha256"] = digest(fake_report)
        del record["record_id"]
        record["record_id"] = "cvr:exact:" + digest(encoded(record))
        with self.assertRaisesRegex(ValueError, "recomputed exact comparison"):
            recheck(encoded(record), fake_report, self.left, self.other, **self.options)

    def test_invalid_times_and_duplicate_record_member(self):
        record, report = execute(self.left, self.other, **self.options)
        duplicate = b'{"record_id":"duplicate",' + encoded(record)[1:]
        with self.assertRaises(ValueError):
            recheck(duplicate, report, self.left, self.other, **self.options)
        record["verification"]["started_at"] = "2099-01-01T00:00:00+00:00"
        del record["record_id"]
        record["record_id"] = "cvr:exact:" + digest(encoded(record))
        with self.assertRaisesRegex(ValueError, "timestamps"):
            recheck(encoded(record), report, self.left, self.other, **self.options)

    def test_cli_no_overwrite_and_invalid_no_verdict(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root/"left").write_bytes(self.left)
            (root/"right").write_bytes(self.other)
            (root/"statement").write_bytes(self.options["statement"])
            out = root/"out"
            args = ["left", "right", "--statement", "statement",
                    "--claim-id", "fixture", "--expected-count", "2"]
            def cli(*parts):
                return subprocess.run([sys.executable, "-m", "axiom.exact_cli", *parts],
                                      cwd=root, capture_output=True, text=True)
            result = cli("run", *args, "--output-dir", "out")
            self.assertEqual(result.returncode, 0, result.stderr)
            before = (out/"report.json").read_bytes()
            self.assertEqual(json.loads(result.stdout)["status"], "REJECTED")
            result = cli("recheck", *args, "--record", "out/record.json", "--report",
                         "out/report.json", "--expect-status", "REJECTED")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(json.loads(result.stdout)["consistent"])
            self.assertEqual(cli("run", *args, "--output-dir", "out").returncode, 2)
            self.assertEqual((out/"report.json").read_bytes(), before)
            (root/"right").write_bytes(b"{}")
            result = cli("run", *args, "--output-dir", "bad")
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")
            self.assertFalse((root/"bad").exists())

    def test_expected_keyset_blocks_coordinated_substitution(self):
        manifest = b'{"format":"AXIOM-EXPECTED-KEYS/0.1","keys":["a","b"]}'
        substituted = payload([("a", "0000"), ("c", "80")])
        # Count and pair alignment alone cannot detect coordinated omission.
        record, report = execute(substituted, substituted, **self.options)
        self.assertEqual(record["verification"]["status"], "ACCEPTED")
        no_manifest = recheck(encoded(record), report, substituted, substituted,
                              **self.options)
        self.assertFalse(no_manifest["expected_keyset_checked"])
        self.assertIsNone(no_manifest["expected_keys_sha256"])
        with self.assertRaisesRegex(ValueError, "expected key manifest"):
            execute(substituted, substituted, expected_keys_bytes=manifest,
                    **self.options)
        with self.assertRaisesRegex(ValueError, "expected key manifest"):
            recheck(encoded(record), report, substituted, substituted,
                    expected_keys_bytes=manifest, **self.options)

    def test_manifest_binds_exact_bytes_and_requires_replay(self):
        manifest = b'{"format":"AXIOM-EXPECTED-KEYS/0.1","keys":["b","a"]}'
        record, report = execute(self.left, self.same, expected_keys_bytes=manifest,
                                 **self.options)
        config = record["verification"]["configuration"]
        self.assertEqual(config[-1], {"path": "expected-keys.json", "sha256": digest(manifest)})
        result = recheck(encoded(record), report, self.left, self.same,
                         expected_keys_bytes=manifest, **self.options)
        self.assertTrue(result["expected_keyset_checked"])
        self.assertEqual(result["expected_keys_sha256"], digest(manifest))
        self.assertFalse(result["truth_established"])
        for wrong in (None, manifest + b"\n",
                      b'{"format":"AXIOM-EXPECTED-KEYS/0.1","keys":["a","b"]}'):
            with self.subTest(wrong=wrong), self.assertRaisesRegex(ValueError, "reconstructed exact export"):
                recheck(encoded(record), report, self.left, self.same,
                        expected_keys_bytes=wrong, **self.options)

    def test_malformed_expected_keys_fail_closed(self):
        malformed = (
            b'{"format":"AXIOM-EXPECTED-KEYS/0.1","keys":[]}',
            b'{"format":"AXIOM-EXPECTED-KEYS/0.1","keys":["a"]}',
            b'{"format":"AXIOM-EXPECTED-KEYS/0.1","keys":["a","a"]}',
            b'{"format":"AXIOM-EXPECTED-KEYS/0.1","keys":["a",true]}',
            b'{"format":"AXIOM-EXPECTED-KEYS/0.1","keys":["a"," "]}',
            b'{"format":"AXIOM-EXPECTED-KEYS/0.1","keys":["a","\\ud800"]}',
            b'{"format":"AXIOM-EXPECTED-KEYS/0.1","keys":["a","b"],"keys":["a","b"]}',
            b'{"format":"AXIOM-EXPECTED-KEYS/0.1","keys":["a","b"],"sample":"unknown"}',
            b'{"format":"future","keys":["a","b"]}',
        )
        for raw in malformed:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                execute(self.left, self.same, expected_keys_bytes=raw, **self.options)

    def test_bound_cli_reports_key_manifest_and_rejects_missing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root/"left").write_bytes(self.left)
            (root/"right").write_bytes(self.same)
            (root/"statement").write_bytes(self.options["statement"])
            manifest = b'{"format":"AXIOM-EXPECTED-KEYS/0.1","keys":["a","b"]}'
            (root/"keys").write_bytes(manifest)
            args = ["left", "right", "--statement", "statement",
                    "--claim-id", "fixture", "--expected-count", "2"]
            def cli(*parts):
                return subprocess.run([sys.executable, "-m", "axiom.exact_cli", *parts],
                                      cwd=root, capture_output=True, text=True)
            result = cli("run", *args, "--expected-keys", "keys", "--output-dir", "out")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(json.loads(result.stdout)["expected_keyset_checked"])
            replay = ["--record", "out/record.json", "--report", "out/report.json"]
            result = cli("recheck", *args, *replay, "--expected-keys", "keys")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["expected_keys_sha256"], digest(manifest))
            result = cli("recheck", *args, *replay)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")

    def test_exact_timestamp_precision_rejects_reversed_submicroseconds(self):
        record, report = execute(self.left, self.same, **self.options)
        def timestamped(start, end):
            record["verification"]["started_at"] = start
            record["verification"]["completed_at"] = end
            record["created_at"] = end
            del record["record_id"]
            record["record_id"] = "cvr:exact:" + digest(encoded(record))
            return encoded(record)
        reversed_times = timestamped("2026-01-01T00:00:00.0000009+00:00",
                                     "2026-01-01T00:00:00.0000001+00:00")
        with self.assertRaisesRegex(ValueError, "timestamps"):
            recheck(reversed_times, report, self.left, self.same, **self.options)
        # Exact ordering also honors UTC offsets and permits trailing zero
        # variants that denote the same instant.
        for start, end in (
            ("2026-01-01T02:00:00.0000001+02:00", "2026-01-01T00:00:00.0000009Z"),
            ("2026-01-01T00:00:00.123456789Z", "2026-01-01T00:00:00.1234567890+00:00"),
        ):
            with self.subTest(start=start, end=end):
                result = recheck(timestamped(start, end), report, self.left, self.same,
                                 **self.options)
                self.assertTrue(result["consistent"])

    def test_cli_rejects_expanding_report_before_creating_output_dir(self):
        from axiom.exact_cli import MAX_FILE_BYTES
        # The mismatched enormous multibyte key appears in first_difference.
        # Its ASCII JSON escape expands the report past the replay limit,
        # although both original files are well below that limit.
        key = "😀" * 1_400_000
        def file_bytes(value):
            return json.dumps({"format": FORMAT, "rows": [{"key": key, "hex": value}]},
                              ensure_ascii=False).encode("utf-8")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for filename, value in (("left", "00"), ("right", "01")):
                raw = file_bytes(value)
                self.assertLess(len(raw), MAX_FILE_BYTES)
                (root/filename).write_bytes(raw)
            (root/"statement").write_bytes(self.options["statement"])
            run = subprocess.run([
                sys.executable, "-m", "axiom.exact_cli", "run", "left", "right",
                "--statement", "statement", "--claim-id", "fixture", "--expected-count", "1",
                "--output-dir", "out"], cwd=root, capture_output=True, text=True)
            self.assertEqual(run.returncode, 2, run.stderr)
            self.assertIn("generated report exceeds local file size limit", run.stderr)
            self.assertEqual(run.stdout, "")
            self.assertFalse((root/"out").exists())

            # A normal non-ASCII mismatch still yields a replayable report.
            key = "😀" * 100
            for filename, value in (("left", "00"), ("right", "01")):
                (root/filename).write_bytes(file_bytes(value))
            common = ["left", "right", "--statement", "statement",
                      "--claim-id", "fixture", "--expected-count", "1"]
            run = subprocess.run([sys.executable, "-m", "axiom.exact_cli", "run",
                                  *common, "--output-dir", "out"], cwd=root,
                                 capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            replay = subprocess.run([sys.executable, "-m", "axiom.exact_cli", "recheck",
                                     *common, "--record", "out/record.json", "--report",
                                     "out/report.json", "--expect-status", "REJECTED"],
                                    cwd=root, capture_output=True, text=True)
            self.assertEqual(replay.returncode, 0, replay.stderr)
            self.assertTrue(json.loads(replay.stdout)["consistent"])

    def test_record_size_preflight(self):
        from unittest.mock import patch
        record, report = execute(self.left, self.same, **self.options)
        limit = len(encoded(record)) - 1
        self.assertLess(len(report), limit)
        with patch("axiom.exact_cli.MAX_FILE_BYTES", limit):
            with self.assertRaisesRegex(ValueError, "generated record exceeds local file size limit"):
                execute(self.left, self.same, **self.options)
