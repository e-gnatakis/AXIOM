"""Verify bounded exact rational affine implications from reviewed explicit evidence."""
import argparse
from fractions import Fraction
from pathlib import Path
import sys

from jsonschema import Draft202012Validator, ValidationError

from axiom.exact import digest, encoded
from axiom.exact_cli import load_json
from axiom.plan_receipt import pinned_bytes
from axiom.polynomial_identity import Budget, ResourceLimit, MAX_INPUT, MAX_REPORT, CLAIM, NAME
from axiom.rational_check import rational, wire
from axiom.validate import SCHEMA_PATH

FORMAT = "AXIOM-LINEAR-IMPLICATION/0.1"
EVIDENCE_FORMAT = "AXIOM-LINEAR-IMPLICATION-EVIDENCE/0.1"
RESULT_FORMAT = "AXIOM-LINEAR-IMPLICATION-RESULT/0.1"
DOMAIN = "rational_assignments_satisfying_all_premises"
ASSERTION_SCHEMA = SCHEMA_PATH.with_name("linear-implication-0.1.schema.json")
EVIDENCE_SCHEMA = SCHEMA_PATH.with_name("linear-implication-evidence-0.1.schema.json")


def bounded_rational(value):
    """Schema bounds literal magnitudes; also reject floats, bools and unreduced values."""
    n, d = value["num"], value["den"]
    if type(n) is not int or type(d) is not int or abs(n) > 10**9 or not 1 <= d <= 10**9:
        raise ValueError("invalid bounded rational literal")
    return rational(value)


def exact_mapping(mapping, names):
    if set(mapping) != set(names):
        raise ValueError("expected exactly all declared variable names")
    return tuple(bounded_rational(mapping[name]) for name in names)


def affine(node, names):
    if node["relation"] != "ge_zero":
        raise ValueError("only explicit affine ge_zero relation supported")
    return (bounded_rational(node["constant"]), *exact_mapping(node["coefficients"], names))


def serialize_affine(values, names):
    return {"relation": "ge_zero", "constant": wire(values[0]),
            "coefficients": {k: wire(v) for k, v in zip(names, values[1:])}}


def evaluate(vector, point, budget):
    value = vector[0]
    for coeff, coordinate in zip(vector[1:], point):
        value = budget.add(value, budget.multiply(coeff, coordinate))
    return value


def combine(premises, weights, slack, width, budget):
    result = [slack, *([Fraction(0)] * (width - 1))]
    for premise, weight in zip(premises, weights):
        for i, coefficient in enumerate(premise):
            result[i] = budget.add(result[i], budget.multiply(weight, coefficient))
    return tuple(result)


def prepare_assertion(raw, schema):
    """Bounded structural/rational preflight only; no proof or witness evaluation."""
    if not 0 < len(raw) <= MAX_INPUT or not 0 < len(schema) <= MAX_INPUT:
        raise ValueError("linear implication assertion/schema size limit")
    document = load_json(raw)
    Draft202012Validator(load_json(schema)).validate(document)
    if document["format"] != FORMAT or document["domain"] != DOMAIN or not CLAIM.fullmatch(document["claim_id"]):
        raise ValueError("invalid exact linear implication identity")
    names = document["variables"]
    if not 1 <= len(names) <= 8 or len(set(names)) != len(names) or not all(NAME.fullmatch(n) for n in names):
        raise ValueError("invalid declared formal variables")
    premises = tuple(affine(node, names) for node in document["premises"])
    conclusion = affine(document["conclusion"], names)
    return document, names, premises, conclusion


def verify(raw, schema, evidence_raw, evidence_schema):
    for blob in (raw, schema, evidence_schema):
        if not 0 < len(blob) <= MAX_INPUT:
            raise ValueError("linear implication input/schema size limit")
    if evidence_raw is not None and not 0 < len(evidence_raw) <= MAX_INPUT:
        raise ValueError("linear implication evidence size limit")
    document, names, premises, conclusion = prepare_assertion(raw, schema)
    evidence = None if evidence_raw is None else load_json(evidence_raw)
    if evidence_raw is not None:
        Draft202012Validator(load_json(evidence_schema)).validate(evidence)
        if evidence["format"] != EVIDENCE_FORMAT or evidence["assertion_sha256"] != digest(raw):
            raise ValueError("evidence assertion identity mismatch")
        point = exact_mapping(evidence["assignment"], names)
        if evidence["kind"] == "nonnegative_combination":
            weights = tuple(bounded_rational(v) for v in evidence["weights"])
            slack = bounded_rational(evidence["slack"])
    result = {"format": RESULT_FORMAT, "claim_id": document["claim_id"], "domain": DOMAIN,
              "variables": names, "assertion_sha256": digest(raw), "assertion_schema_sha256": digest(schema),
              "evidence_sha256": None if evidence_raw is None else digest(evidence_raw),
              "evidence_schema_sha256": digest(evidence_schema), "evidence_kind": None if evidence is None else evidence["kind"],
              "status": "INCONCLUSIVE", "reason": "no_evidence" if evidence is None else None,
              "implication_established": False, "nonvacuity_established": False,
              "combined_affine": None, "witness": None, "solver_completeness_claimed": False,
              "scientific_truth_established": False, "canonical_promotion_authorized": False,
              "producer_authenticated": False}
    budget = Budget()
    if evidence is not None:
        try:
            values = tuple(evaluate(p, point, budget) for p in premises)
            actual_goal = evaluate(conclusion, point, budget)
            witness = {"assignment": {k: wire(v) for k, v in zip(names, point)},
                       "premise_values": [wire(v) for v in values], "conclusion_value": wire(actual_goal)}
            if any(v < 0 for v in values):
                result["reason"] = "assignment_does_not_satisfy_all_premises"
            elif evidence["kind"] == "counterexample":
                if actual_goal < 0:
                    result.update(status="REJECTED", nonvacuity_established=True, witness=witness)
                else:
                    result["reason"] = "assignment_does_not_violate_conclusion"
            elif len(weights) != len(premises):
                result["reason"] = "weight_count_differs_from_premises"
            elif slack < 0 or any(w < 0 for w in weights):
                result["reason"] = "negative_multiplier_or_slack"
            else:
                combined = combine(premises, weights, slack, len(conclusion), budget)
                if combined != conclusion:
                    result["reason"] = "combined_affine_differs_from_conclusion"
                elif actual_goal < 0:
                    # An impossible invariant if exact arithmetic and direct
                    # feasibility agree; fail closed, not a proof or refutation.
                    raise ValueError("combination and direct witness invariant failed")
                else:
                    result.update(status="ACCEPTED", implication_established=True, nonvacuity_established=True,
                                  combined_affine=serialize_affine(combined, names), witness=witness)
        except ResourceLimit as exc:
            result["reason"] = str(exc)
    result["arithmetic_operations"] = budget.operations
    if len(encoded(result)) + 1 > MAX_REPORT:
        result.update(status="INCONCLUSIVE", reason="report_limit", implication_established=False,
                      nonvacuity_established=False, combined_affine=None, witness=None)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assertion", type=Path)
    parser.add_argument("--input-sha256", required=True)
    parser.add_argument("--schema-sha256", required=True)
    parser.add_argument("--evidence", type=Path)
    parser.add_argument("--evidence-sha256")
    parser.add_argument("--evidence-schema-sha256", required=True)
    parser.add_argument("--expect-status", required=True, choices=("ACCEPTED", "REJECTED", "INCONCLUSIVE"))
    parser.add_argument("--compare-report", type=Path)
    parser.add_argument("--report-sha256")
    args = parser.parse_args(argv)
    try:
        if (args.evidence is None) != (args.evidence_sha256 is None):
            raise ValueError("evidence requires independent raw digest")
        if (args.compare_report is None) != (args.report_sha256 is None):
            raise ValueError("saved report requires independent raw digest")
        raw = pinned_bytes(args.assertion, args.input_sha256, MAX_INPUT)
        schema = pinned_bytes(ASSERTION_SCHEMA, args.schema_sha256, MAX_INPUT)
        evidence_schema = pinned_bytes(EVIDENCE_SCHEMA, args.evidence_schema_sha256, MAX_INPUT)
        evidence_raw = None if args.evidence is None else pinned_bytes(args.evidence, args.evidence_sha256, MAX_INPUT)
        result = verify(raw, schema, evidence_raw, evidence_schema)
        if result["status"] != args.expect_status:
            raise ValueError("linear implication outcome differs from independent expectation")
        output = encoded(result) + b"\n"
        if len(output) > MAX_REPORT:
            raise ValueError("linear implication report size limit")
        if args.compare_report is not None and pinned_bytes(args.compare_report, args.report_sha256, MAX_REPORT) != output:
            raise ValueError("saved report differs from independently recomputed linear implication result")
    except ValidationError:
        parser.error("linear implication assertion or evidence schema validation failed")
    except (OSError, ValueError, TypeError, KeyError, RecursionError) as exc:
        parser.error(f"linear implication check failed: {exc}")
    sys.stdout.buffer.write(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
