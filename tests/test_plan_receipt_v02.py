"""Actual pinned plan 0.7 receipt replay while preserving legacy 0.1 bytes."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from axiom.exact import encoded
from axiom.plan_receipt import RECEIPT_SCHEMA, RECEIPT_SCHEMA_02
from axiom.verification_plan import PLAN_SCHEMA_06, PLAN_SCHEMA_07

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
SCHEMA_02_PIN = "5efc61b52d24c6dfdeb52c02b8ad6ffd405662101c9a7c8635f75c5d2077b52b"
FORMAL_PINS = {
    "complete": ("94eaa47821cb75d14f12c413834cef0c11522b61d5c10ee22592944ebcd56c3b",
                 "75f710805f903344a47b714be048cdcc91fefa9215497319392474c5a6d3cbe9",
                 "70613d3961844ee682d2579decb85cb84a03fd24e6e0bafeac81e4f46976c8a9",
                 "a33b800f59e745367ef987494375e4ddc75826355387f352cd89ea0a6766acc5", (8,0)),
    "blocked": ("7ea7dde2eb68e430074dd7249dcbcb278b33e5dbbd1c8acea46195fdd89fbb1c",
                "748c51dd4503defbe6d151e4957e4fbd9de62840cc3484e1c4316a7c02b70dae",
                "cd5118cd0e05404928a73e2edf614bb77773e00c7835754df50905acb836d274",
                "7102020953ac98d8f8ed8961d79c5d9764036476778d64d8e21dcce09b4d1baf", (5,3)),
}
LONGLEY = EXAMPLES / "longley-native-rounding"
LONGLEY_PINS = (
    "c70d6ff889454fdde0ea57ed6dee1e8510d600c64f062376a3a01ca2f9af9cb2",
    "920fa3644cdf9120ce50d8c9471363e6772ca204f22d87aad5dff782467c76c1",
    "bfe6c54e83794a77acf4f26f4650879f550e3e686e0f6d64a009e1ea1154c649",
    "72eff40f408c0d20126474a8ce0d509489d2a3c49c2768cae2d78c3bf3ab1831",
)
LEGACY_PINS = {
    "dependency-plan-v06.json": "993f5d52883517baf0407966da7f69e2756c2e1813a4faf55269ba328cecd93c",
    "dependency-plan-all-executed-v06.json": "091af5d9d43760f0b7659a923fa3f25be6f9673b8999aac714abafd43180db33",
}


def digest(raw):
    return sha256(raw).hexdigest()


def sha(path):
    return digest(path.read_bytes())


def cli(module, *args):
    return subprocess.run([sys.executable, "-m", module, *map(str,args)],
                          capture_output=True, timeout=30)


class FormalReceiptTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.work = Path(work.name)
        self.plan = EXAMPLES/"formal-plans"/"complete.json"
        self.report = self.work/"report.json"
        self.receipt = self.work/"receipt.json"
        self.assertEqual(sha(RECEIPT_SCHEMA_02), SCHEMA_02_PIN)

    def plan_report(self, expected_exit, version="0.7"):
        args = [self.plan,"--root",EXAMPLES,"--plan-sha256",sha(self.plan)]
        if version=="0.7":
            args += ["--plan-schema-sha256",sha(PLAN_SCHEMA_07)]
        result=cli("axiom.verification_plan",*args)
        self.assertEqual(result.returncode,expected_exit,result.stderr)
        self.report.write_bytes(result.stdout)

    def command(self, operation, version="0.2", **changes):
        args={"plan":self.plan,"root":EXAMPLES,"plan-sha256":sha(self.plan),
              "plan-schema-sha256":sha(PLAN_SCHEMA_07 if version=="0.2" else PLAN_SCHEMA_06),
              "report":self.report,"report-sha256":sha(self.report),
              "receipt-schema-sha256":sha(RECEIPT_SCHEMA_02 if version=="0.2" else RECEIPT_SCHEMA)}
        if operation=="verify": args.update(receipt=self.receipt,**{"receipt-sha256":sha(self.receipt)})
        args.update(changes)
        explicit=[] if version is None else ["--receipt-version",version]
        # Legacy default uses 0.1 schema pins; no explicit flag.
        return cli("axiom.plan_receipt",operation,*explicit,
                   *(part for k,v in args.items() for part in ("--"+k,v)))

    def create(self, expected_exit=0):
        self.plan_report(expected_exit)
        result=self.command("create")
        self.assertEqual(result.returncode,0,result.stderr)
        self.receipt.write_bytes(result.stdout)
        return json.loads(result.stdout)

    def refused(self,result):
        self.assertEqual(result.returncode,2,result.stderr)
        self.assertEqual(result.stdout,b"")
        self.assertNotIn(b"Traceback",result.stderr)

    def test_actual_complete_and_blocked_formal_receipt(self):
        for variant in ("complete","blocked"):
            with self.subTest(variant=variant):
                self.plan=EXAMPLES/"formal-plans"/f"{variant}.json"
                p,r,c,v,counts=FORMAL_PINS[variant]
                self.assertEqual(sha(self.plan),p)
                receipt=self.create(1 if variant=="blocked" else 0)
                self.assertEqual(sha(self.report),r)
                self.assertEqual(sha(self.receipt),c)
                self.assertEqual(receipt["format"],"AXIOM-PLAN-RECEIPT/0.2")
                self.assertEqual(receipt["counts"],dict(zip(("executed","not_run"),counts)))
                report=json.loads(self.report.read_bytes())
                for step,actual in zip(receipt["steps"],report["steps"],strict=True):
                    self.assertEqual(step["preflight_pins"],actual["preflight_pins"])
                    declared={x["role"]:x["sha256"] for x in step["declared_artifacts"]}
                    for artifact in step["declared_artifacts"]:
                        self.assertEqual(sha(EXAMPLES/artifact["path"]),artifact["sha256"])
                    declared.update({name.removesuffix("_sha256"):pin for name,pin in step["schema_pins"].items()})
                    self.assertEqual(declared,step["preflight_pins"])
                    self.assertEqual(step["preflight_status"],"PIN_CHECKED")
                    if step["state"]=="NOT_RUN":
                        self.assertIsNone(step["envelope_status"])
                        self.assertIsNone(step["envelope_sha256"])
                        self.assertTrue(step["blocked_by"])
                    else:
                        self.assertEqual(step["envelope_status"],actual["envelope"]["status"])
                        self.assertEqual(step["envelope_sha256"],digest(encoded(actual["envelope"])))
                by_id={s["id"]:s for s in receipt["steps"]}
                self.assertEqual(by_id["box-refutation"]["decision_status"],"REJECTED")
                self.assertEqual(by_id["box-refutation"]["envelope_status"],"CERTIFICATE_VALID")
                self.assertEqual(by_id["box-nonproof"]["decision_status"],"INCONCLUSIVE")
                if variant=="blocked":
                    self.assertEqual(by_id["function"]["state"],"NOT_RUN")
                    self.assertIn("certificate",by_id["function"]["preflight_pins"])
                    self.assertIn("evidence",by_id["linear-proof"]["preflight_pins"])
                    self.assertEqual(by_id["linear-proof"]["state"],"NOT_RUN")
                verified=self.command("verify")
                self.assertEqual(verified.returncode,0,verified.stderr)
                self.assertEqual(digest(verified.stdout),v)
                self.assertFalse(json.loads(verified.stdout)["received_receipt_paths_accessed"])

    def test_saved_report_rechecked_after_actual_receipt_replay(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from axiom import plan_receipt
        self.create()
        original_report = self.report.read_bytes()
        original_receipt = self.receipt.read_bytes()
        args = SimpleNamespace(plan=self.plan, root=EXAMPLES,
            plan_sha256=sha(self.plan), plan_schema_sha256=sha(PLAN_SCHEMA_07),
            report=self.report, report_sha256=digest(original_report),
            receipt=self.receipt, receipt_sha256=digest(original_receipt),
            receipt_schema_sha256=SCHEMA_02_PIN)
        real_run = plan_receipt.run_plan
        for method in (plan_receipt.receipt_bytes_v02, plan_receipt.verify_v02):
            for change in (lambda: self.report.write_bytes(original_report+b" "), self.report.unlink):
                with self.subTest(method=method.__name__, change=change.__name__):
                    self.report.write_bytes(original_report)
                    def run_and_change(*a, **kw):
                        actual = real_run(*a, **kw)
                        self.assertEqual(actual["counts"], {"executed": 8, "not_run": 0})
                        change()
                        return actual
                    with patch.object(plan_receipt, "run_plan", side_effect=run_and_change) as backend:
                        with self.assertRaises((ValueError, OSError)):
                            method(args)
                        self.assertEqual(backend.call_count, 1)
        self.report.write_bytes(original_report)
        self.assertEqual(plan_receipt.receipt_bytes_v02(args), original_receipt)
        self.assertEqual(json.loads(plan_receipt.verify_v02(args))["status"], "CONSISTENT")

    def test_longley_generic_pinned_bundle(self):
        self.plan=LONGLEY/"receipt-plan-v07.json"
        self.assertEqual(sha(self.plan),LONGLEY_PINS[0])
        receipt=self.create()
        self.assertEqual(sha(self.report),LONGLEY_PINS[1])
        self.assertEqual(self.report.read_bytes(),(LONGLEY/"receipt-plan-report-v07.json").read_bytes())
        self.assertEqual(sha(self.receipt),LONGLEY_PINS[2])
        self.assertEqual(self.receipt.read_bytes(),(LONGLEY/"receipt-v02.json").read_bytes())
        self.assertEqual(receipt["counts"],{"executed":3,"not_run":0})
        self.assertEqual([x["decision_status"] for x in receipt["steps"]],
                         ["REJECTED","ACCEPTED","ACCEPTED"])
        self.assertTrue(all(x["envelope_status"]=="CERTIFICATE_VALID" for x in receipt["steps"]))
        check=self.command("verify")
        self.assertEqual(check.returncode,0,check.stderr)
        self.assertEqual(digest(check.stdout),LONGLEY_PINS[3])
        self.assertFalse(json.loads(check.stdout)["canonical_promotion_authorized"])

    def test_legacy_default_and_explicit_bytes_unchanged(self):
        for name,pin in LEGACY_PINS.items():
            self.plan=EXAMPLES/"check-plan"/name
            self.plan_report(0 if "all-executed" in name else 1,version="0.6")
            old=self.command("create",version=None)
            explicit=self.command("create",version="0.1")
            self.assertEqual(old.returncode,0,old.stderr)
            self.assertEqual(explicit.returncode,0,explicit.stderr)
            self.assertEqual(old.stdout,explicit.stdout)
            self.assertEqual(digest(old.stdout),pin)

    def test_repinned_corrupt_report_or_receipt_refused(self):
        self.plan=EXAMPLES/"formal-plans"/"blocked.json"
        original=self.create(1)
        raw=self.receipt.read_bytes()
        for change in (
                lambda r:r["steps"][0]["declared_artifacts"][0].update(path="../escape"),
                lambda r:r["steps"][0]["preflight_pins"].update(certificate="0"*64),
                lambda r:r["steps"][0].update(envelope_status="ACCEPTED"),
                lambda r:r.update(canonical_promotion_authorized=True),
                lambda r:r["steps"].reverse()):
            changed=deepcopy(original)
            change(changed)
            self.receipt.write_bytes(encoded(changed)+b"\n")
            self.refused(self.command("verify"))
        self.receipt.write_bytes(raw)
        saved=self.report.read_bytes()
        self.report.write_bytes(saved+b" ")
        self.refused(self.command("verify"))
        report=json.loads(saved)
        report["steps"][0]["decision_status"]="REJECTED"
        self.report.write_bytes(json.dumps(report,indent=2).encode()+b"\n")
        changed=deepcopy(original)
        changed["report_sha256"]=sha(self.report)
        changed["steps"][0]["decision_status"]="REJECTED"
        self.receipt.write_bytes(encoded(changed)+b"\n")
        self.refused(self.command("verify"))

    def test_explicit_version_and_pin_gate(self):
        self.create()
        for pin in ("plan-sha256","report-sha256","receipt-sha256","plan-schema-sha256","receipt-schema-sha256"):
            self.refused(self.command("verify",**{pin:"0"*64}))
        self.refused(self.command("verify",root=self.work))
        self.refused(self.command("create",version="0.1"))
        self.plan=EXAMPLES/"check-plan"/"dependency-plan-all-executed-v06.json"
        self.plan_report(0,version="0.6")
        self.refused(self.command("create",version="0.2"))
