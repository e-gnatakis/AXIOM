"""Actual dependency plan 0.7 formal execution and independently pinned negative controls."""
from copy import deepcopy
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from jsonschema import ValidationError

from axiom.exact import digest,encoded
from axiom.exact_cli import load_json
from axiom.formal_plan import execute_formal,validate_envelope
from axiom.local_check import validate_result_envelope
from axiom.verification_plan import PLAN_SCHEMA_07,PLAN_FORMAT_07,run_plan,serialized
from axiom.linear_implication import verify,ASSERTION_SCHEMA,EVIDENCE_SCHEMA
from axiom.validate import SCHEMA_PATH

ROOT=Path(__file__).resolve().parents[1]/"examples"
PLAN=ROOT/"formal-plans"
PLAN_PIN=digest(PLAN_SCHEMA_07.read_bytes())
COMPLETE="94eaa47821cb75d14f12c413834cef0c11522b61d5c10ee22592944ebcd56c3b"
BLOCKED="7ea7dde2eb68e430074dd7249dcbcb278b33e5dbbd1c8acea46195fdd89fbb1c"

class FormalPlanTests(unittest.TestCase):
    def run_fixture(self,name,root=ROOT,path=None):
        path=PLAN/(name+".json") if path is None else path
        return run_plan(path,root,digest(path.read_bytes()),plan_schema_sha256=PLAN_PIN)

    def test_actual_complete_and_blocked(self):
        self.assertEqual(digest((PLAN/"complete.json").read_bytes()),COMPLETE)
        self.assertEqual(digest((PLAN/"blocked.json").read_bytes()),BLOCKED)
        for name,expected in [("complete",8),("blocked",5)]:
            plan=load_json((PLAN/(name+".json")).read_bytes())
            by_id={s["id"]:s for s in plan["steps"]}
            with patch("axiom.formal_plan.execute_formal",wraps=execute_formal) as actual, \
                 patch("axiom.formal_plan.linear_implication.verify",wraps=verify) as linear_actual:
                report=self.run_fixture(name)
                self.assertEqual(linear_actual.call_count,2 if name=="complete" else 0)
                self.assertEqual(actual.call_count,expected)
                self.assertEqual({c.args[0]["id"] for c in actual.call_args_list},
                                 {e["id"] for e in report["steps"] if e["state"]=="EXECUTED"})
            self.assertEqual(report["counts"],{"executed":expected,"not_run":8-expected})
            self.assertEqual(report["plan_schema_sha256"],PLAN_PIN)
            self.assertFalse(report["canonical_promotion_authorized"])
            entries={s["id"]:s for s in report["steps"]}
            for step in report["steps"]:
                declared=by_id[step["id"]]
                self.assertEqual(step["preflight_status"],"PIN_CHECKED")
                self.assertEqual(step["preflight_pins"]["report"],declared["report"]["sha256"])
                if step["state"]=="EXECUTED":
                    envelope=step["envelope"]
                    self.assertEqual(validate_envelope(envelope),envelope)
                    self.assertEqual(validate_result_envelope(envelope),envelope)
                    self.assertEqual(step["decision_status"],declared["expected_status"])
                    self.assertEqual(encoded(envelope["result"])+b"\n",(ROOT/declared["report"]["path"]).read_bytes())
                else:
                    self.assertIsNone(step["envelope"])
                    self.assertEqual(step["decision_status"],"NOT_RUN")
            self.assertEqual(entries["box-refutation"]["envelope"]["status"],"CERTIFICATE_VALID")
            self.assertEqual(entries["box-refutation"]["decision_status"],"REJECTED")
            self.assertEqual(entries["box-nonproof"]["envelope"]["status"],"INCONCLUSIVE")
            self.assertIsNone(entries["box-nonproof"]["envelope"]["result"]["counterexample"])
            if name=="blocked":
                self.assertEqual({s["id"] for s in report["steps"] if s["state"]=="NOT_RUN"},
                                 {"function","linear-proof","linear-nonproof"})
                self.assertEqual(entries["function"]["blocked_by"][0]["observed_status"],"REJECTED")
                self.assertEqual(entries["linear-proof"]["blocked_by"][0]["observed_status"],"NOT_RUN")
                self.assertEqual(entries["linear-nonproof"]["blocked_by"][0]["observed_status"],"NOT_RUN")

    def test_cli_raw_report_replay(self):
        for name,pin,exit_status in [("complete",COMPLETE,0),("blocked",BLOCKED,1)]:
            path=PLAN/(name+".json")
            cmd=[sys.executable,"-m","axiom.verification_plan",str(path),"--root",str(ROOT),
                 "--plan-sha256",pin,"--plan-schema-sha256",PLAN_PIN]
            got=subprocess.run(cmd,capture_output=True)
            self.assertEqual(got.returncode,exit_status,got.stderr)
            with tempfile.TemporaryDirectory() as tmp:
                report=Path(tmp)/"report.json";report.write_bytes(got.stdout)
                replay=subprocess.run(cmd+["--compare-report",str(report),"--report-sha256",digest(got.stdout)],capture_output=True)
                self.assertEqual(replay.returncode,exit_status)
                self.assertEqual(replay.stdout,got.stdout)
                # Equivalent JSON with altered bytes and a newly reviewed-looking
                # raw pin does not pass exact independently recomputed replay.
                report.write_bytes(encoded(load_json(got.stdout))+b"\n")
                broken=subprocess.run(cmd+["--compare-report",str(report),"--report-sha256",digest(report.read_bytes())],capture_output=True)
                self.assertEqual(broken.returncode,2)
                self.assertFalse(broken.stdout)
                broken=subprocess.run(cmd+["--compare-report",str(report)],capture_output=True)
                self.assertEqual(broken.returncode,2)

    def test_saved_aggregate_report_pin_refuses_before_backend_preflight(self):
        path=PLAN/"complete.json"
        valid=(serialized(self.run_fixture("complete"))+"\n").encode("utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            report=Path(tmp)/"report.json"
            report.write_bytes(valid+b" ")
            for target,pin in [(report,digest(valid)),
                               (report,"malformed"),
                               (Path(tmp)/"missing.json",digest(valid))]:
                with self.subTest(target=target,pin=pin), \
                     patch("axiom.verification_plan.prepare_step",
                           side_effect=AssertionError("must refuse before preparing steps")), \
                     patch("axiom.formal_plan.execute_formal",
                           side_effect=AssertionError("must refuse before backend execution")):
                    with self.assertRaises((ValueError,OSError)):
                        run_plan(path,ROOT,COMPLETE,compare_report=target,
                                 plan_schema_sha256=PLAN_PIN,report_sha256=pin)

    def test_saved_aggregate_report_rechecked_after_actual_execution(self):
        path=PLAN/"complete.json"
        expected=self.run_fixture("complete")
        valid=(serialized(expected)+"\n").encode("utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            report=Path(tmp)/"report.json";report.write_bytes(valid)
            with patch("axiom.formal_plan.execute_formal",wraps=execute_formal) as actual:
                checked=run_plan(path,ROOT,COMPLETE,compare_report=report,
                                 plan_schema_sha256=PLAN_PIN,report_sha256=digest(valid))
                self.assertEqual(actual.call_count,8)
                self.assertEqual(checked,expected)
            def execute_then_change(*args,**kwargs):
                result=execute_formal(*args,**kwargs)
                report.write_bytes(valid+b" ")
                return result
            with patch("axiom.formal_plan.execute_formal",side_effect=execute_then_change) as actual:
                with self.assertRaisesRegex(ValueError,"artifact SHA-256 differs from independent pin"):
                    run_plan(path,ROOT,COMPLETE,compare_report=report,
                             plan_schema_sha256=PLAN_PIN,report_sha256=digest(valid))
                self.assertEqual(actual.call_count,8)

    def test_native_finite_blocked_structural_preflight(self):
        from axiom.finite_check import FINITE_SCHEMA
        from axiom.local_check import check_finite
        from axiom.verification_plan import PLAN_FORMAT_06
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); gate = root / 'gate.json'; blocked = root / 'blocked.json'; path = root / 'plan.json'
            base = {'format': 'AXIOM-FINITE-ASSERTION/0.1', 'claim_id': 'finite-fixture',
                    'variables': [{'name': 'x', 'min': 0, 'max': 2}], 'assumptions': [],
                    'conclusion': {'terms': {'x': 1}, 'op': 'le', 'rhs': 1}}
            gate.write_bytes(encoded(base) + b'\n')
            good = {**base, 'claim_id': 'blocked-claim'}
            cases = [b'not json\n', encoded({**base, 'claim_id': 'other-claim'}) + b'\n',
                     encoded({**good, 'variables': [{'name': 'x', 'min': 0.0, 'max': 2}]}) + b'\n',
                     encoded({**good, 'variables': [{'name': 'x', 'min': 0, 'max': 10000}]}) + b'\n',
                     encoded(good) + b' ' * (256 * 1024)]
            def write_plan(raw, fmt=PLAN_FORMAT_07):
                blocked.write_bytes(raw)
                steps = []
                for name, artifact, claim, status, requires in [
                    ('finite', gate, 'finite-fixture', 'REJECTED', []),
                    ('blocked', blocked, 'blocked-claim', 'ACCEPTED',
                     [{'step_id': 'finite', 'required_status': 'ACCEPTED'}])]:
                    steps.append({'id': name, 'method': 'check-finite',
                                  'artifact': {'path': artifact.name, 'sha256': digest(artifact.read_bytes())},
                                  'schema_sha256': digest(FINITE_SCHEMA.read_bytes()),
                                  'claim_id': claim, 'expected_status': status, 'requires': requires})
                path.write_bytes(encoded({'format': fmt, 'plan_id': 'native-finite-preflight', 'steps': steps}) + b'\n')
                return digest(path.read_bytes())
            for i, raw in enumerate(cases):
                with self.subTest(case=i):
                    pin = write_plan(raw)
                    with patch('axiom.verification_plan.check_finite', wraps=check_finite) as actual:
                        with self.assertRaisesRegex(ValueError, 'step blocked preflight'):
                            run_plan(path, root, pin, plan_schema_sha256=PLAN_PIN)
                        actual.assert_not_called()
            pin = write_plan(encoded(good) + b'\n')
            with patch('axiom.verification_plan.check_finite', wraps=check_finite) as actual:
                report = run_plan(path, root, pin, plan_schema_sha256=PLAN_PIN)
                self.assertEqual(report['counts'], {'executed': 1, 'not_run': 1})
                self.assertEqual(actual.call_count, 1)
                self.assertEqual(report['steps'][1]['state'], 'NOT_RUN')
                self.assertIsNone(report['steps'][1]['envelope'])
                self.assertEqual(report['steps'][0]['envelope']['result']['counterexample']['assignment'], {'x': 2})
            pin = write_plan(cases[0], PLAN_FORMAT_06)
            with patch('axiom.verification_plan.check_finite', wraps=check_finite) as actual:
                legacy = run_plan(path, root, pin)
                self.assertEqual(legacy['counts'], {'executed': 1, 'not_run': 1})
                self.assertEqual(actual.call_count, 1)

    def test_preflight_even_blocked_and_repinned_forgery(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"examples";shutil.copytree(ROOT/"formal-plans",root/"formal-plans")
            path=root/"formal-plans/blocked.json";plan=load_json(path.read_bytes())
            function=next(s for s in plan["steps"] if s["id"]=="function")
            certificate=root/function["certificate"]["path"];original=certificate.read_bytes()
            certificate.write_bytes(original+b"\n")
            with patch("axiom.formal_plan.execute_formal",side_effect=AssertionError("must preflight all")):
                with patch("axiom.formal_plan.linear_implication.verify",side_effect=AssertionError("no linear backend before preflight")):
                    with self.assertRaisesRegex(ValueError,"function preflight"):
                        self.run_fixture("blocked",root,path)
            cert=load_json(original);cert["operand_terms"]["left_numerator"][0]["coefficient"]["num"]=True
            certificate.write_bytes(encoded(cert)+b"\n");function["certificate"]["sha256"]=digest(certificate.read_bytes())
            report=root/function["report"]["path"];data=load_json(report.read_bytes())
            data["certificate_sha256"]=function["certificate"]["sha256"]
            report.write_bytes(encoded(data)+b"\n");function["report"]["sha256"]=digest(report.read_bytes())
            path.write_bytes(encoded(plan)+b"\n")
            with patch("axiom.formal_plan.execute_formal",side_effect=AssertionError("must preflight all")):
                with self.assertRaisesRegex(ValueError,"function preflight"):
                    self.run_fixture("blocked",root,path)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"examples";shutil.copytree(ROOT/"formal-plans",root/"formal-plans")
            path=root/"formal-plans/complete.json";plan=load_json(path.read_bytes())
            identity=next(s for s in plan["steps"] if s["id"]=="identity")
            certificate=root/identity["certificate"]["path"];cert=load_json(certificate.read_bytes())
            cert["left_terms"][0]["coefficient"]["num"]+=1
            certificate.write_bytes(encoded(cert)+b"\n");identity["certificate"]["sha256"]=digest(certificate.read_bytes())
            report=root/identity["report"]["path"];data=load_json(report.read_bytes())
            data["certificate_sha256"]=identity["certificate"]["sha256"]
            report.write_bytes(encoded(data)+b"\n");identity["report"]["sha256"]=digest(report.read_bytes())
            path.write_bytes(encoded(plan)+b"\n")
            with self.assertRaisesRegex(ValueError,"identity failed"):
                self.run_fixture("complete",root,path)

    def test_graph_schema_and_report_negatives(self):
        path=PLAN/"complete.json"
        with self.assertRaisesRegex(ValueError,"requires independently"):
            run_plan(path,ROOT,COMPLETE)
        with self.assertRaises(ValueError):
            run_plan(path,ROOT,COMPLETE,plan_schema_sha256="0"*64)
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)/"plan.json";original=load_json(path.read_bytes())
            for kind in ("cycle","unknown","incompatible","old-format"):
                plan=deepcopy(original)
                if kind=="cycle":
                    next(s for s in plan["steps"] if s["id"]=="identity")["requires"]=[{"step_id":"linear-proof","required_status":"ACCEPTED"}]
                elif kind=="unknown":
                    plan["steps"][0]["requires"][0]["step_id"]="unknown"
                elif kind=="incompatible":
                    plan["steps"][0]["requires"][0]["required_status"]="SAT"
                else:
                    plan["format"]="AXIOM-CHECK-PLAN/0.6"
                target.write_bytes(encoded(plan)+b"\n")
                with patch("axiom.formal_plan.execute_formal",side_effect=AssertionError("must preflight graph")):
                    if kind=="old-format":
                        with self.assertRaises(ValidationError):
                            run_plan(target,ROOT,digest(target.read_bytes()))
                    else:
                        with self.assertRaises(ValueError):
                            self.run_fixture("complete",ROOT,target)

    def test_actual_linear_no_evidence_and_legacy_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"examples";shutil.copytree(ROOT/"formal-plans",root/"formal-plans")
            shutil.copytree(ROOT/"minimal",root/"minimal")
            path=root/"formal-plans/plan.json";original=load_json((PLAN/"complete.json").read_bytes())
            linear=deepcopy(next(s for s in original["steps"] if s["id"]=="linear-nonproof"))
            linear["requires"]=[{"step_id":"bundle","required_status":"VALIDATED"}]
            linear["evidence"]=None
            raw=(root/linear["artifact"]["path"]).read_bytes()
            result=verify(raw,ASSERTION_SCHEMA.read_bytes(),None,EVIDENCE_SCHEMA.read_bytes())
            report=root/linear["report"]["path"];report.write_bytes(encoded(result)+b"\n")
            linear["report"]["sha256"]=digest(report.read_bytes())
            bundle_path=root/"minimal/bundle.json";bundle=load_json(bundle_path.read_bytes())
            plan={"format":PLAN_FORMAT_07,"plan_id":"mixed-legacy-formal",
                  "steps":[linear,{"id":"bundle","method":"validate-bundle","bundle":"minimal",
                    "manifest_sha256":digest(bundle_path.read_bytes()),"schema_sha256":digest(SCHEMA_PATH.read_bytes()),
                    "expected_bundle_id":bundle["bundle_id"],"requires":[]}]}
            path.write_bytes(encoded(plan)+b"\n")
            result=self.run_fixture("complete",root,path)
            self.assertEqual(result["counts"],{"executed":2,"not_run":0})
            self.assertEqual(result["steps"][0]["decision_status"],"VALIDATED")
            self.assertEqual(result["steps"][1]["decision_status"],"INCONCLUSIVE")
            self.assertEqual(result["steps"][1]["envelope"]["result"]["reason"],"no_evidence")

    def test_repinned_blocked_nested_report_malformed(self):
        # A reviewed-looking new raw digest cannot make malformed structure
        # eligible, even if a dependency later prevents actual execution.
        mutations=[
            ("linear-proof",lambda d:d.update(witness="malformed",combined_affine=123)),
            ("linear-proof",lambda d:d["witness"].update(assignment={"x":{"num":1,"den":3}})),
            ("linear-proof",lambda d:d["witness"].update(premise_values=[{"num":0,"den":1}])),
            ("linear-proof",lambda d:d["witness"].update(conclusion_value={"num":2,"den":2})),
            ("linear-proof",lambda d:d["combined_affine"].update(coefficients={"wrong":{"num":1,"den":1}})),
            ("linear-proof",lambda d:d["combined_affine"].update(constant={"num":0,"den":1,"extra":True})),
            ("linear-nonproof",lambda d:d.update(reason=123)),
            ("box-nonproof",lambda d:d["leaves"][0].update(coefficients="malformed")),
            ("box-nonproof",lambda d:d["leaves"][0].update(box=[{"lower":{"num":0,"den":1}}])),
            ("box-nonproof",lambda d:d["leaves"][0].update(path="000000000")),
            ("box-nonproof",lambda d:d["leaves"].pop()),
            ("box-nonproof",lambda d:d["leaves"][0]["box"][0].update(upper={"num":1,"den":8})),
            ("box-nonproof",lambda d:d.update(root_tensor_coefficients=[[{"num":1,"den":1}],[]])),
            ("box-nonproof",lambda d:d.update(coverage_complete="true")),
        ]
        for step_id,mutate in mutations:
            with self.subTest(step=step_id,mutation=mutate),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp)/"examples";shutil.copytree(ROOT/"formal-plans",root/"formal-plans")
                path=root/"formal-plans/blocked.json";plan=load_json(path.read_bytes())
                # Box nonproof normally runs in blocked fixture; additionally
                # block it so structural validation cannot be attributed to execution.
                box=next(s for s in plan["steps"] if s["id"]=="box-nonproof")
                box["requires"][0]["required_status"]="ACCEPTED"
                step=next(s for s in plan["steps"] if s["id"]==step_id)
                report=root/step["report"]["path"];data=load_json(report.read_bytes())
                mutate(data)
                report.write_bytes(encoded(data)+b"\n")
                step["report"]["sha256"]=digest(report.read_bytes())
                path.write_bytes(encoded(plan)+b"\n")
                with patch("axiom.formal_plan.execute_formal",side_effect=AssertionError("no backend before complete preflight")), \
                     patch("axiom.formal_plan.linear_implication.verify",side_effect=AssertionError("no linear backend before preflight")), \
                     patch("axiom.formal_plan.bernstein_box.verify",side_effect=AssertionError("no box backend before preflight")):
                    with self.assertRaisesRegex(ValueError,step_id+" preflight"):
                        self.run_fixture("blocked",root,path)

    def test_actual_box_producer_decisive_report_shapes(self):
        from axiom.bernstein_box import verify as produce_box,BOX_SCHEMA
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"examples";shutil.copytree(ROOT/"formal-plans",root/"formal-plans")
            path=root/"formal-plans/producer.json";original=load_json((PLAN/"complete.json").read_bytes())
            source_step=next(s for s in original["steps"] if s["id"]=="box-nonproof")
            for case,status in (("box-proof","ACCEPTED"),("box-refutation","REJECTED")):
                base=root/"formal-plans/artifacts"/case
                raw=(base/"assertion.json").read_bytes()
                report=produce_box(raw,BOX_SCHEMA.read_bytes())
                self.assertEqual(report["status"],status)
                dst=base/"producer-report.json";dst.write_bytes(encoded(report)+b"\n")
                step=deepcopy(source_step);step.update(id=case,claim_id=report["claim_id"],requires=[],expected_status=status,
                    artifact={"path":str((base/"assertion.json").relative_to(root)),"sha256":digest(raw)},
                    report={"path":str(dst.relative_to(root)),"sha256":digest(dst.read_bytes())})
                path.write_bytes(encoded({"format":PLAN_FORMAT_07,"plan_id":case,"steps":[step]})+b"\n")
                result=self.run_fixture("complete",root,path)
                self.assertEqual(result["counts"],{"executed":1,"not_run":0})
                self.assertEqual(result["steps"][0]["decision_status"],status)
                self.assertEqual(result["steps"][0]["envelope"]["status"],status)
