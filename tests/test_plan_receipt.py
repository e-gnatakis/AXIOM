"""Portable receipts are exact local replays, not trusted incoming summaries."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from axiom.exact import encoded
from axiom.plan_receipt import RECEIPT_SCHEMA, MAX_RECEIPT_BYTES
from axiom.verification_plan import PLAN_SCHEMA_06

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cli(module, *args):
    return subprocess.run([sys.executable, "-m", module, *map(str, args)],
                          capture_output=True, timeout=30)


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.work = Path(work.name)
        self.plan = EXAMPLES / "check-plan/dependency-plan-v06.json"
        self.report = self.work / "report.json"
        self.receipt = self.work / "receipt.json"

    def run_plan(self, plan, code):
        result = cli("axiom.verification_plan", plan, "--root", EXAMPLES,
                     "--plan-sha256", sha(plan))
        self.assertEqual(result.returncode, code, result.stderr)
        self.report.write_bytes(result.stdout)

    def args(self, command, **changes):
        args = {
            "plan": self.plan, "root": EXAMPLES, "plan-sha256": sha(self.plan),
            "report": self.report, "report-sha256": sha(self.report),
            "plan-schema-sha256": sha(PLAN_SCHEMA_06),
            "receipt-schema-sha256": sha(RECEIPT_SCHEMA),
        }
        if command == "verify":
            args.update(receipt=self.receipt, **{"receipt-sha256":sha(self.receipt)})
        args.update(changes)
        return cli("axiom.plan_receipt", command,
                   *(part for key, value in args.items() for part in ("--"+key, value)))

    def create(self, code=1):
        self.run_plan(self.plan, code)
        result = self.args("create")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.receipt.write_bytes(result.stdout)
        return json.loads(result.stdout)

    def rejected(self, result):
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout, b"")
        self.assertNotIn(b"Traceback", result.stderr)

    def test_real_mixed_and_all_executed_receipt(self):
        for name, code, counts in (("dependency-plan-v06.json", 1, (5,3)),
                                   ("dependency-plan-all-executed-v06.json", 0, (8,0))):
            self.plan = EXAMPLES/"check-plan"/name
            receipt = self.create(code)
            self.assertEqual(receipt["plan_exit_code"], code)
            self.assertEqual(receipt["counts"], dict(zip(("executed","not_run"), counts)))
            by_id = {x["id"]:x for x in receipt["steps"]}
            report = json.loads(self.report.read_bytes())
            self.assertEqual(by_id["archive-rejected"]["decision_status"], "REJECTED")
            self.assertEqual(by_id["rational-inconclusive"]["decision_status"], "INCONCLUSIVE")
            self.assertFalse(receipt["canonical_promotion_authorized"])
            for entry, actual in zip(receipt["steps"], report["steps"]):
                expected = hashlib.sha256(encoded(actual["envelope"])).hexdigest() if actual["envelope"] else None
                self.assertEqual(entry["envelope_sha256"], expected)
                for artifact in entry["declared_artifacts"]:
                    self.assertEqual(sha(EXAMPLES/artifact["path"]), artifact["sha256"])
            verification = self.args("verify")
            self.assertEqual(verification.returncode, 0, verification.stderr)
            result = json.loads(verification.stdout)
            self.assertEqual(result["status"], "CONSISTENT")
            self.assertEqual(result["plan_exit_code"], code)
            self.assertFalse(result["received_receipt_paths_accessed"])

    def test_repinned_receipt_forgery(self):
        original = self.create()
        for change in (
                lambda r:r["counts"].update(executed=8,not_run=0),
                lambda r:r["steps"][2].update(state="EXECUTED",decision_status="ACCEPTED"),
                lambda r:r["steps"][1].update(decision_status="ACCEPTED"),
                lambda r:r["steps"][0]["declared_artifacts"][0].update(path="../escape"),
                lambda r:r["steps"][0]["declared_artifacts"][0].update(sha256="0"*64),
                lambda r:r["steps"][0].update(envelope_sha256="0"*64),
                lambda r:r.update(canonical_promotion_authorized=True),
                lambda r:r["steps"].reverse()):
            receipt = copy.deepcopy(original)
            change(receipt)
            self.receipt.write_bytes(encoded(receipt)+b"\n")
            self.rejected(self.args("verify"))
        self.receipt.write_bytes(b" "* (MAX_RECEIPT_BYTES+1))
        self.rejected(self.args("verify"))
        self.receipt.write_bytes(encoded(original)[:-1])
        self.rejected(self.args("verify"))

    def test_coordinated_report_and_receipt_forgery_exact_bytes(self):
        receipt = self.create()
        original_report = self.report.read_bytes()
        report = json.loads(original_report)
        report["steps"][1]["decision_status"] = "ACCEPTED"
        self.report.write_bytes(json.dumps(report,indent=2).encode()+b"\n")
        receipt["report_sha256"] = sha(self.report)
        receipt["steps"][1]["decision_status"] = "ACCEPTED"
        self.receipt.write_bytes(encoded(receipt)+b"\n")
        self.rejected(self.args("verify"))
        self.report.write_bytes(original_report+b" ")
        self.rejected(self.args("create"))
        self.report.write_bytes(original_report[:-1])
        self.rejected(self.args("create"))

    def test_wrong_pins_missing_local_artifact_and_unsupported_version(self):
        self.create()
        for pin in ("plan-sha256","report-sha256","plan-schema-sha256","receipt-schema-sha256","receipt-sha256"):
            self.rejected(self.args("verify", **{pin:"0"*64}))
        self.rejected(self.args("verify", root=self.work))
        previous = EXAMPLES/"check-plan/polynomial-record-plan-v05.json"
        self.run_plan(previous, 0)
        self.rejected(self.args("create", plan=previous, **{"plan-sha256":sha(previous)}))
