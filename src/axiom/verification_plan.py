"""Orchestrate explicitly pinned local AXIOM checks; never infer or execute a method."""
import argparse
import json
from pathlib import Path
import re
from types import SimpleNamespace

from jsonschema import Draft202012Validator, ValidationError

from axiom.exact import digest, encoded
from axiom.exact_cli import _read_local, load_json, MAX_FILE_BYTES
from axiom.local_check import check_bundle, check_exact, check_smt, check_finite, check_finite_record, check_rational_record, check_polynomial_record, FINITE_RESULT_SCHEMA, provenance_hashes, validate_result_envelope
from axiom.finite_check import FINITE_SCHEMA
from axiom.rational_check import RATIONAL_SCHEMA
from axiom.rational_record import RATIONAL_RESULT_SCHEMA
from axiom.polynomial_check import POLYNOMIAL_SCHEMA
from axiom.polynomial_record import POLYNOMIAL_RESULT_SCHEMA
from axiom.safe_read import open_regular
from axiom.validate import BundleValidationError, SCHEMA_PATH

FORMAT = "AXIOM-CHECK-PLAN/0.1"
RESULT_FORMAT = "AXIOM-CHECK-PLAN-RESULT/0.1"
PLAN_SCHEMA = SCHEMA_PATH.with_name("check-plan-0.1.schema.json")
PLAN_FORMAT_02 = "AXIOM-CHECK-PLAN/0.2"
RESULT_FORMAT_02 = "AXIOM-CHECK-PLAN-RESULT/0.2"
PLAN_SCHEMA_02 = SCHEMA_PATH.with_name("check-plan-0.2.schema.json")
PLAN_FORMAT_03 = "AXIOM-CHECK-PLAN/0.3"
RESULT_FORMAT_03 = "AXIOM-CHECK-PLAN-RESULT/0.3"
PLAN_SCHEMA_03 = SCHEMA_PATH.with_name("check-plan-0.3.schema.json")
PLAN_FORMAT_04 = "AXIOM-CHECK-PLAN/0.4"
RESULT_FORMAT_04 = "AXIOM-CHECK-PLAN-RESULT/0.4"
PLAN_SCHEMA_04 = SCHEMA_PATH.with_name("check-plan-0.4.schema.json")
PLAN_FORMAT_05 = "AXIOM-CHECK-PLAN/0.5"
RESULT_FORMAT_05 = "AXIOM-CHECK-PLAN-RESULT/0.5"
PLAN_SCHEMA_05 = SCHEMA_PATH.with_name("check-plan-0.5.schema.json")
PLAN_FORMAT_06 = "AXIOM-CHECK-PLAN/0.6"
RESULT_FORMAT_06 = "AXIOM-CHECK-PLAN-RESULT/0.6"
PLAN_SCHEMA_06 = SCHEMA_PATH.with_name("check-plan-0.6.schema.json")
PLAN_FORMAT_07 = "AXIOM-CHECK-PLAN/0.7"
RESULT_FORMAT_07 = "AXIOM-CHECK-PLAN-RESULT/0.7"
PLAN_SCHEMA_07 = SCHEMA_PATH.with_name("check-plan-0.7.schema.json")
FORMAL_METHODS = frozenset(("verify-identity-certificate", "verify-interval-certificate", "verify-box-certificate",
                            "verify-rational-function-certificate", "check-linear-evidence", "check-box-nonnegativity"))
MAX_PLAN_BYTES = 256 * 1024


def rooted_path(root, relative, *, directory=False):
    """Reject lexical escapes and every symlink component below a trusted root."""
    parts = relative.split("/")
    if (any(p in ("", ".", "..") or "\\" in p or ":" in p for p in parts)
            or any(ord(c) < 32 for c in relative)):
        raise ValueError("unsafe relative artifact path")
    current = root
    for i, part in enumerate(parts):
        current = current / part
        if current.is_symlink():
            raise ValueError("symlink artifact path")
        if i < len(parts) - 1 or directory:
            if not current.is_dir():
                raise ValueError("expected artifact directory")
        elif not current.is_file():
            raise ValueError("expected regular artifact file")
    current.resolve(strict=True).relative_to(root)
    return current


def checked_artifact(root, spec):
    path = rooted_path(root, spec["path"])
    if digest(_read_local(path)) != spec["sha256"]:
        raise ValueError("artifact digest differs from reviewed plan")
    return path


def load_plan(path, expected_sha, plan_schema_sha256=None):
    if re.fullmatch(r"[a-f0-9]{64}", expected_sha) is None:
        raise ValueError("expected lowercase SHA-256 plan digest")
    with open_regular(path) as file:
        raw = file.read(MAX_PLAN_BYTES + 1)
    if len(raw) > MAX_PLAN_BYTES:
        raise ValueError("plan exceeds local file size limit")
    if digest(raw) != expected_sha:
        raise ValueError("plan digest differs from independent expectation")
    plan = load_json(raw)
    schema_path = PLAN_SCHEMA
    if isinstance(plan, dict):
        if plan.get("format") == PLAN_FORMAT_02:
            schema_path = PLAN_SCHEMA_02
        elif plan.get("format") == PLAN_FORMAT_03:
            schema_path = PLAN_SCHEMA_03
        elif plan.get("format") == PLAN_FORMAT_04:
            schema_path = PLAN_SCHEMA_04
        elif plan.get("format") == PLAN_FORMAT_05:
            schema_path = PLAN_SCHEMA_05
        elif plan.get("format") == PLAN_FORMAT_06:
            schema_path = PLAN_SCHEMA_06
        elif plan.get("format") == PLAN_FORMAT_07:
            schema_path = PLAN_SCHEMA_07
    schema_raw = schema_path.read_bytes()
    if schema_path == PLAN_SCHEMA_07:
        if plan_schema_sha256 is None or digest(schema_raw) != plan_schema_sha256:
            raise ValueError("plan 0.7 requires independently pinned exact schema")
    elif plan_schema_sha256 is not None:
        raise ValueError("independent plan schema argument is reserved for 0.7")
    schema = load_json(schema_raw)
    Draft202012Validator(schema).validate(plan)
    ids = set()
    for step in plan["steps"]:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]*", step["id"]):
            raise ValueError("invalid step identifier")
        if step["id"] in ids:
            raise ValueError("duplicate step identifier")
        ids.add(step["id"])
        for field in ("expected_count", "timeout_ms"):
            if field in step and type(step[field]) is not int:
                raise ValueError("expected a JSON integer for " + field)
        if "source_commit" in step and not re.fullmatch(r"[a-f0-9]{7,64}", step["source_commit"]):
            raise ValueError("invalid source commit")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]*", plan["plan_id"]):
        raise ValueError("invalid plan identifier")
    return plan


# Status means a verified method outcome, not the archive transport status.
OUTCOMES = {
    "validate-bundle": {"VALIDATED"},
    "replay-exact": {"ACCEPTED", "REJECTED"},
    "check-smt2": {"SAT", "UNSAT"},
    "check-finite": {"ACCEPTED", "REJECTED", "INCONCLUSIVE"},
    "replay-finite-record": {"ACCEPTED", "REJECTED", "INCONCLUSIVE"},
    "replay-rational-record": {"ACCEPTED", "REJECTED", "INCONCLUSIVE"},
    "replay-polynomial-record": {"ACCEPTED", "REJECTED", "INCONCLUSIVE"},
    **{method: {"ACCEPTED", "REJECTED"} if method.startswith("verify-") else
       {"ACCEPTED", "REJECTED", "INCONCLUSIVE"} for method in FORMAL_METHODS},
}


def dependency_order(steps):
    """Validate all edges and sort with declaration order as the ready-node tie break."""
    by_id = {step["id"]: step for step in steps}
    dependencies = {}
    for step in steps:
        seen = set()
        for req in step["requires"]:
            predecessor = req["step_id"]
            if predecessor not in by_id:
                raise ValueError(f"step {step['id']} requires unknown step {predecessor}")
            if predecessor in seen:
                raise ValueError(f"step {step['id']} repeats prerequisite {predecessor}")
            if req["required_status"] not in OUTCOMES[by_id[predecessor]["method"]]:
                raise ValueError(f"step {step['id']} requires incompatible status from {predecessor}")
            seen.add(predecessor)
        dependencies[step["id"]] = seen
    completed = set()
    order = []
    while len(order) < len(steps):
        ready = next((step for step in steps if step["id"] not in completed
                      and dependencies[step["id"]] <= completed), None)
        if ready is None:
            raise ValueError("dependency cycle in plan")
        order.append(ready)
        completed.add(ready["id"])
    return order


def decision_status(method, result):
    if method in FORMAL_METHODS:
        status = result["decision_status"]
    elif method.startswith("replay-"):
        status = result["result"]["recorded_status"]
    else:
        status = result["status"]
    if status not in OUTCOMES[method]:
        raise ValueError("unexpected method outcome")
    return status


def prepare_step(step, root, *, validate_native_finite=False):
    """Preflight pinned inputs for all steps before performing a single check."""
    method = step["method"]
    if method in FORMAL_METHODS:
        from axiom.formal_plan import prepare_formal
        return prepare_formal(step, root, rooted_path)
    if method == "validate-bundle":
        bundle = rooted_path(root, step["bundle"], directory=True)
        pins = {"bundle_manifest": step["manifest_sha256"], "schema": step["schema_sha256"]}
        checked_artifact(root, {"path": step["bundle"] + "/bundle.json",
                                "sha256": pins["bundle_manifest"]})
        if digest(SCHEMA_PATH.read_bytes()) != pins["schema"]:
            raise ValueError("built-in schema differs from reviewed plan")
        return bundle, pins
    if method == "replay-exact":
        paths = {role: checked_artifact(root, spec) for role, spec in step["artifacts"].items()}
        pins = {role: spec["sha256"] for role, spec in step["artifacts"].items()}
        args = SimpleNamespace(**paths, expected_count=step["expected_count"],
                               claim_id=step["claim_id"], claim_kind=step["claim_kind"],
                               source_commit=step.get("source_commit"),
                               report_sha256=pins["report"], expect_status=step["expected_status"])
        return args, pins
    if method == "check-smt2":
        path = checked_artifact(root, step["artifact"])
        args = SimpleNamespace(smt2=path, input_sha256=step["artifact"]["sha256"],
                               timeout_ms=step["timeout_ms"], expect_status=step["expected_status"],
                               expect_solver_version=step["solver_version"])
        return args, {"smt2": args.input_sha256}
    if method == "check-finite":
        path = checked_artifact(root, step["artifact"])
        schema_raw = FINITE_SCHEMA.read_bytes()
        if digest(schema_raw) != step["schema_sha256"]:
            raise ValueError("finite assertion schema differs from reviewed plan")
        if validate_native_finite:
            from axiom.finite_check import validate_assertion, MAX_INPUT
            with open_regular(path) as stream:
                raw = stream.read(MAX_INPUT + 1)
            if len(raw) > MAX_INPUT or digest(raw) != step["artifact"]["sha256"]:
                raise ValueError("finite assertion size or digest differs from reviewed plan")
            doc, _, _ = validate_assertion(raw, schema_raw)
            if doc["claim_id"] != step["claim_id"]:
                raise ValueError("finite assertion claim identity differs from reviewed plan")
        args = SimpleNamespace(assertion=path, input_sha256=step["artifact"]["sha256"],
                               schema_sha256=step["schema_sha256"], claim_id=step["claim_id"],
                               expect_status=step["expected_status"])
        return args, {"assertion": args.input_sha256, "schema": args.schema_sha256}
    if method == "replay-finite-record":
        assertion = checked_artifact(root, step["artifact"])
        record = checked_artifact(root, step["record"])
        report = checked_artifact(root, step["report"])
        if (digest(FINITE_SCHEMA.read_bytes()) != step["schema_sha256"]
                or digest(FINITE_RESULT_SCHEMA.read_bytes()) != step["envelope_schema_sha256"]):
            raise ValueError("finite replay schema differs from reviewed plan")
        args = SimpleNamespace(assertion=assertion, input_sha256=step["artifact"]["sha256"],
                               schema_sha256=step["schema_sha256"], envelope_schema_sha256=step["envelope_schema_sha256"],
                               record=record, record_sha256=step["record"]["sha256"],
                               report=report, report_sha256=step["report"]["sha256"],
                               claim_id=step["claim_id"], claim_kind=step["claim_kind"], source_commit=step.get("source_commit"),
                               expect_status=step["expected_status"])
        return args, {"assertion": args.input_sha256, "schema": args.schema_sha256,
                      "envelope_schema": args.envelope_schema_sha256, "record": args.record_sha256,
                      "report": args.report_sha256}
    if method == "replay-rational-record":
        assertion = checked_artifact(root, step["artifact"])
        record = checked_artifact(root, step["record"])
        report = checked_artifact(root, step["report"])
        if (digest(RATIONAL_SCHEMA.read_bytes()) != step["schema_sha256"]
                or digest(RATIONAL_RESULT_SCHEMA.read_bytes()) != step["result_schema_sha256"]):
            raise ValueError("rational replay schema differs from reviewed plan")
        args = SimpleNamespace(assertion=assertion, input_sha256=step["artifact"]["sha256"],
                               schema_sha256=step["schema_sha256"], result_schema_sha256=step["result_schema_sha256"],
                               record=record, record_sha256=step["record"]["sha256"],
                               report=report, report_sha256=step["report"]["sha256"],
                               claim_id=step["claim_id"], claim_kind=step["claim_kind"], source_commit=step.get("source_commit"),
                               expect_status=step["expected_status"])
        return args, {"assertion": args.input_sha256, "schema": args.schema_sha256,
                      "result_schema": args.result_schema_sha256, "record": args.record_sha256,
                      "report": args.report_sha256}
    if method == "replay-polynomial-record":
        assertion = checked_artifact(root, step["artifact"])
        record = checked_artifact(root, step["record"])
        report = checked_artifact(root, step["report"])
        if (digest(POLYNOMIAL_SCHEMA.read_bytes()) != step["schema_sha256"]
                or digest(POLYNOMIAL_RESULT_SCHEMA.read_bytes()) != step["result_schema_sha256"]):
            raise ValueError("polynomial replay schema differs from reviewed plan")
        args = SimpleNamespace(assertion=assertion, input_sha256=step["artifact"]["sha256"],
                               schema_sha256=step["schema_sha256"], result_schema_sha256=step["result_schema_sha256"],
                               record=record, record_sha256=step["record"]["sha256"],
                               report=report, report_sha256=step["report"]["sha256"],
                               claim_id=step["claim_id"], claim_kind=step["claim_kind"], source_commit=step.get("source_commit"),
                               expect_status=step["expected_status"])
        return args, {"assertion": args.input_sha256, "schema": args.schema_sha256,
                      "result_schema": args.result_schema_sha256, "record": args.record_sha256,
                      "report": args.report_sha256}
    raise ValueError("unsupported explicit method")


def run_plan(path, root, expected_sha, compare_report=None, *, plan_schema_sha256=None, report_sha256=None):
    """Collect actual local check envelopes only after every expectation succeeds."""
    if root.is_symlink() or not root.is_dir():
        raise ValueError("expected a local root directory")
    root = root.resolve(strict=True)
    plan = load_plan(path, expected_sha, plan_schema_sha256)
    formal = plan["format"] == PLAN_FORMAT_07
    if formal and (compare_report is None) != (report_sha256 is None):
        raise ValueError("plan 0.7 saved report requires independent raw digest")
    if not formal and report_sha256 is not None:
        raise ValueError("raw plan report pin is reserved for 0.7")
    saved_formal_report = None
    if formal and compare_report is not None:
        # The independently pinned aggregate archive is also an input. Refuse an
        # invalid pin before even preparing a step, not after launching backends.
        from axiom.plan_receipt import pinned_bytes
        saved_formal_report = pinned_bytes(compare_report, report_sha256, MAX_FILE_BYTES)
    # Check every path and pin before executing an SMT worker or any other method.
    dependent = plan["format"] in (PLAN_FORMAT_06, PLAN_FORMAT_07)
    steps = dependency_order(plan["steps"]) if dependent else plan["steps"]
    prepared = []
    for step in steps:
        try:
            prepared.append(prepare_step(step, root, validate_native_finite=formal))
        except (ValueError, OSError, TypeError, KeyError, ValidationError, RecursionError) as exc:
            raise ValueError(f"step {step['id']} preflight: {exc}") from exc
    entries = []
    outcomes = {}
    for step, (arg, pins) in zip(steps, prepared):
        method = step["method"]
        if dependent:
            blockers = [
                {**req, "observed_status": outcomes[req["step_id"]]}
                for req in step["requires"]
                if outcomes[req["step_id"]] != req["required_status"]
            ]
            if blockers:
                outcomes[step["id"]] = "NOT_RUN"
                entries.append({"id": step["id"], "state": "NOT_RUN",
                                "decision_status": "NOT_RUN", "requires": step["requires"],
                                "blocked_by": blockers, "envelope": None})
                if formal:
                    entries[-1].update(method=method, preflight_pins=pins, preflight_status="PIN_CHECKED")
                continue
        try:
            if method in FORMAL_METHODS:
                from axiom.formal_plan import execute_formal
                result = execute_formal(step, arg, pins)
            elif method == "validate-bundle":
                result = check_bundle(arg, pins)
                if result["result"]["bundle_id"] != step["expected_bundle_id"]:
                    raise ValueError("bundle identity differs from reviewed plan")
            elif method == "replay-exact":
                result = check_exact(arg, pins)
                if result["result"]["recorded_status"] != step["expected_status"]:
                    raise ValueError("recorded status differs from reviewed plan")
            elif method == "check-smt2":
                result = check_smt(arg)
                if result["status"] != step["expected_status"]:
                    raise ValueError("SMT status differs from reviewed plan")
            elif method == "check-finite":
                result = check_finite(arg)
            elif method == "replay-finite-record":
                result = check_finite_record(arg)
            elif method == "replay-rational-record":
                result = check_rational_record(arg)
            elif method == "replay-polynomial-record":
                result = check_polynomial_record(arg)
            else:
                raise ValueError("unsupported explicit method")
            if method not in FORMAL_METHODS:
                validate_result_envelope(result)
            if dependent:
                outcome = decision_status(method, result)
            if provenance_hashes(result) != pins:
                raise ValueError("recomputed provenance differs from reviewed plan")
        except (ValueError, OSError, TypeError, KeyError, ValidationError, BundleValidationError, RecursionError) as exc:
            raise ValueError(f"step {step['id']} failed: {exc}") from exc
        if dependent:
            outcomes[step["id"]] = outcome
            entries.append({"id": step["id"], "state": "EXECUTED",
                            "decision_status": outcome, "requires": step["requires"],
                            "blocked_by": [], "envelope": result})
            if formal:
                entries[-1].update(method=method, preflight_pins=pins, preflight_status="PIN_CHECKED")
        else:
            entries.append({"id": step["id"], "envelope": result})
    report = {
        "format": {PLAN_FORMAT_02: RESULT_FORMAT_02, PLAN_FORMAT_03: RESULT_FORMAT_03, PLAN_FORMAT_04: RESULT_FORMAT_04, PLAN_FORMAT_05: RESULT_FORMAT_05, PLAN_FORMAT_06: RESULT_FORMAT_06, PLAN_FORMAT_07: RESULT_FORMAT_07}.get(plan["format"], RESULT_FORMAT),
        "plan_id": plan["plan_id"],
        "plan_sha256": expected_sha,
        "status": "ALL_EXPECTATIONS_MET",
        "steps": entries,
        "claim_outcome": None,
        "truth_established": False,
        "producer_authenticated": False,
        "canonical_promotion_authorized": False,
    }
    if dependent:
        skipped = sum(value == "NOT_RUN" for value in outcomes.values())
        report["status"] = "COMPLETED_WITH_NOT_RUN" if skipped else "ALL_EXPECTATIONS_MET"
        report["counts"] = {"executed": len(entries) - skipped, "not_run": skipped}
    if formal:
        report["plan_schema_sha256"] = plan_schema_sha256
    # The pretty-printed CLI output must fit its own bounded report reader.
    if len(serialized(report).encode("utf-8")) + 1 > MAX_FILE_BYTES:
        raise ValueError("plan report exceeds local file size limit")
    if compare_report is not None:
        if formal:
            # Preserve the final pin check too: changes during a valid replay
            # must not silently become the received aggregate report.
            if pinned_bytes(compare_report, report_sha256, MAX_FILE_BYTES) != saved_formal_report:
                raise ValueError("saved raw report changed during plan 0.7 replay")
            if saved_formal_report != (serialized(report) + "\n").encode("utf-8"):
                raise ValueError("saved raw report differs from independently recomputed plan 0.7")
        else:
            saved = load_json(_read_local(compare_report))
            if encoded(saved) != encoded(report):
                raise ValueError("saved report differs from independently recomputed plan")
    return report


def serialized(report):
    return json.dumps(report, indent=2, allow_nan=False)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--root", type=Path, required=True, help="trusted local artifact directory")
    parser.add_argument("--plan-sha256", required=True, help="independently reviewed digest of raw plan bytes")
    parser.add_argument("--compare-report", type=Path, help="require equality with a separately received report")
    parser.add_argument("--plan-schema-sha256", help="required independent exact plan schema pin for 0.7")
    parser.add_argument("--report-sha256", help="required independent raw saved report pin for 0.7 replay")
    args = parser.parse_args(argv)
    try:
        report = run_plan(args.plan, args.root, args.plan_sha256, args.compare_report,
                          plan_schema_sha256=args.plan_schema_sha256, report_sha256=args.report_sha256)
        output = serialized(report)
    except ValidationError as exc:
        pointer = "/".join(map(str, exc.absolute_path))
        parser.error(f"plan schema validation failed at {pointer or '<root>'}")
    except (OSError, ValueError, TypeError, KeyError, BundleValidationError, RecursionError) as exc:
        parser.error(f"plan failed: {exc}")
    print(output)
    return 1 if report["status"] == "COMPLETED_WITH_NOT_RUN" else 0


if __name__ == "__main__":
    raise SystemExit(main())
