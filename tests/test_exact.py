import hashlib
import json
import struct
import unittest

from axiom.exact import compare, encoded, run


class ExactPairsTests(unittest.TestCase):
    def setUp(self):
        self.rows = [("a", b"1"), ("b", b"2")]
        self.options = dict(expected_count=2, statement=b"Keyed outputs agree.", claim_id="example",
                            projection=b"read named rows", reference_bytes=b"reference data",
                            candidate_bytes=b"candidate data")

    def test_order_does_not_change_results(self):
        record, raw = run(self.rows, reversed(self.rows), **self.options)
        self.assertEqual(json.loads(raw)["matched"], 2)
        verification = record["verification"]
        self.assertEqual(verification["status"], "ACCEPTED")
        self.assertEqual(verification["method"], "reproduction")
        self.assertEqual(verification["report"]["sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(record.pop("record_id"), "cvr:exact:" + hashlib.sha256(encoded(record)).hexdigest())

    def test_no_tolerance_or_implicit_numeric_coercion(self):
        values = [(struct.pack(">d", 0.0), struct.pack(">d", -0.0)), (b"0", b"false")]
        for left, right in values:
            record, raw = run([("a", left), self.rows[1]], [("a", right), self.rows[1]], **self.options)
            self.assertEqual(record["verification"]["status"], "REJECTED")
            self.assertEqual(json.loads(raw)["first_difference"], "a")
            self.assertEqual(json.loads(raw)["mismatched"], 1)

    def test_incomplete_ambiguous_or_misaligned_data_have_no_verdict(self):
        for other in ([], self.rows[:1], self.rows + self.rows, [("x", b"1"), ("b", b"2")],
                      [(" ", b"v")], [("a", b"")], [("a", True)]):
            with self.subTest(other=other), self.assertRaises(ValueError):
                compare(self.rows, other, expected_count=2)
        for count in (True, 0, 1, 2.0):
            with self.assertRaises(ValueError):
                compare(self.rows, self.rows, expected_count=count)

    def test_reject_missing_inputs_and_unpinned_revision(self):
        for key in ("statement", "projection", "reference_bytes", "candidate_bytes"):
            with self.assertRaises(ValueError):
                run(self.rows, self.rows, **dict(self.options, **{key: b""}))
        with self.assertRaises(ValueError):
            run(self.rows, self.rows, source_commit="main", **self.options)
