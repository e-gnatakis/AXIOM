import os
import unittest
from unittest.mock import patch
from pathlib import Path
from axiom import carcara_adapter as a, carcara_plan as p
from axiom.exact_cli import load_json

class ReportV2(unittest.TestCase):
    def make_report(self, output=None, failure=None, platform=True, version="0.2", saved=None):
        raw=b"x"; pin=a.sha(raw)
        refs={role:{"sha256":pin,"path":role} for role in p.ROLES}
        doc={"plan_id":"test-v2","artifacts":refs,"expected_verdict":"VALID"}
        args={"allow_carcara": True, "report_version":version}
        if saved is not None:
            args.update(report_raw=saved, report_sha256=a.sha(saved))
        with patch.object(p,"prepare",return_value=(doc,{role:raw for role in p.ROLES})), \
             patch.object(a,"EXPECTED_EXECUTABLE_SHA256",pin),patch.object(a,"EXECUTABLE_SIZE",1), \
             patch.object(a,"supported_platform",return_value=platform), \
             patch.object(a,"sealed",side_effect=lambda *args:os.open("/dev/null",os.O_RDONLY)), \
             patch.object(a,"run_bounded",return_value=output,side_effect=failure):
            return p.execute(b"plan",a.sha(b"plan"),Path("."),**args)

    def test_completed_outputs(self):
        for out,verdict,reason in (
            ((0,b"valid\n",b""),"VALID",None),
            ((0,b"holey\n",b""),"HOLEY",None),
            ((1,b"invalid\n",b"diagnostic"),"INVALID",None),
            ((0,b"valid\n",b"diagnostic"),"INCONCLUSIVE","UNEXPECTED_PROCESS_RESULT"),
            ((2,b"",b""),"INCONCLUSIVE","UNEXPECTED_PROCESS_RESULT"),
        ):
            with self.subTest(out=out):
                raw=self.make_report(out); r=load_json(raw)
                self.assertEqual(r["format"],"AXIOM-CARCARA-LOCAL-REPORT/0.2")
                self.assertEqual((r["checker_verdict"],r["checker_accepted"]),(verdict,verdict=="VALID"))
                self.assertEqual(r["stderr_sha256"],a.sha(out[2]))
                self.assertIs(r["stderr_empty"],not out[2])
                self.assertEqual(r["inconclusive_reason"],reason)
                for flag in ("source_authenticated","producer_authenticated","scientific_truth_established","canonical_promotion_authorized"):
                    self.assertIs(r[flag],False)
                self.assertEqual(self.make_report(out,saved=raw),raw)

    def test_incomplete_capture(self):
        for platform,error,reason in (
            (False,None,"UNSUPPORTED_PLATFORM"),(True,TimeoutError(),"TIMEOUT"),
            (True,a.OutputLimitError("checker output limit"),"OUTPUT_LIMIT"),(True,OSError(),"EXECUTION_ERROR"),
        ):
            with self.subTest(reason=reason):
                r=load_json(self.make_report(failure=error,platform=platform))
                self.assertEqual(r["checker_verdict"],"INCONCLUSIVE")
                self.assertEqual(r["inconclusive_reason"],reason)
                for field in ("returncode","stdout_sha256","stderr_sha256","stderr_empty"):
                    self.assertIsNone(r[field])

    def test_v1_projection_unchanged(self):
        r=load_json(self.make_report((0,b"valid\n",b""),version="0.1"))
        self.assertEqual(r["format"],"AXIOM-CARCARA-LOCAL-REPORT/0.1")
        self.assertEqual(set(r),{"format","plan_id","plan_sha256","method","artifact_sha256","expected_verdict","checker_verdict","checker_accepted","expectation_matched","returncode","stdout_sha256","scientific_truth_established","producer_authenticated","canonical_promotion_authorized","source_authenticated"})

    def test_wrong_version_replay_refusal(self):
        raw=self.make_report((0,b"valid\n",b""),version="0.1")
        with self.assertRaisesRegex(ValueError,"saved report differs"):
            self.make_report((0,b"valid\n",b""),saved=raw)

if __name__=="__main__":
    unittest.main()
