"""Check exact rational-function equality on the explicit common rational domain."""
import argparse
from pathlib import Path
import sys

from jsonschema import Draft202012Validator, ValidationError

from axiom.exact import digest, encoded
from axiom.exact_cli import load_json
from axiom.plan_receipt import pinned_bytes
from axiom.polynomial_identity import (
    FORMAT as POLYNOMIAL_FORMAT, MAX_INPUT, MAX_REPORT, Budget, ResourceLimit,
    combine, direct, multiply, normalize, terms, validate_ast, witness,
)
from axiom.rational_check import wire
from axiom.validate import SCHEMA_PATH

FORMAT = "AXIOM-RATIONAL-FUNCTION-IDENTITY/0.1"
RESULT_FORMAT = "AXIOM-RATIONAL-FUNCTION-IDENTITY-RESULT/0.1"
DOMAIN = "common_rational_nonzero_denominators"
FUNCTION_SCHEMA = SCHEMA_PATH.with_name("rational-function-identity-0.1.schema.json")
MAX_OPERAND_DEGREE = 2


def operands(document, schema):
    if (not isinstance(document, dict) or set(document) !=
            {"format", "claim_id", "variables", "domain", "left", "right"}):
        raise ValueError("unexpected rational-function identity fields")
    if document["format"] != FORMAT or document["domain"] != DOMAIN:
        raise ValueError("expected exact common rational domain")
    names = document["variables"]
    if not isinstance(names, list) or not 1 <= len(names) <= 3:
        raise ValueError("expected one to three declared variables")
    sides = [document[k] for k in ("left", "right")]
    if any(not isinstance(side, dict) or set(side) != {"numerator", "denominator"} for side in sides):
        raise ValueError("expected precisely numerator and denominator")
    p, q, r, s = [side[k] for side in sides for k in ("numerator", "denominator")]
    # Bound all four ASTs together before recursive schema validation. Two
    # synthetic add nodes reserve two of the 128 nodes and one depth level.
    validate_ast({"format": POLYNOMIAL_FORMAT, "claim_id": document["claim_id"],
                  "variables": names, "left": {"op": "add", "args": [p, q]},
                  "right": {"op": "add", "args": [r, s]}}, {"type": "object"})
    Draft202012Validator(schema).validate(document)
    return p, q, r, s


def verify(raw, schema):
    if len(raw) > MAX_INPUT or len(schema) > MAX_INPUT:
        raise ValueError("input size limit")
    document = load_json(raw)
    nodes = operands(document, load_json(schema))
    names = document["variables"]
    budget = Budget()
    result = {
        "format": RESULT_FORMAT, "claim_id": document["claim_id"], "variables": names,
        "domain": DOMAIN, "assertion_sha256": digest(raw), "schema_sha256": digest(schema),
        "scope": "rational assignments where both original denominators are nonzero",
        "operand_terms": None, "cross_difference_terms": None, "denominator_product_terms": None,
        "domain_witness": None, "reason": None, "status": "INCONCLUSIVE",
        "common_domain_nonempty_established": False, "rational_function_identity_established": False,
        "equal_defined_domains_established": False, "equality_at_undefined_points_established": False,
        "scientific_truth_established": False, "producer_authenticated": False,
        "canonical_promotion_authorized": False,
    }
    try:
        polynomials = [normalize(node, names, budget) for node in nodes]
        if any(sum(k) > MAX_OPERAND_DEGREE for poly in polynomials for k in poly):
            raise ResourceLimit("operand_degree_limit")
        p, q, r, s = polynomials
        if not q or not s:
            result["reason"] = "identically_zero_denominator"
        else:
            d = combine(multiply(p, s, budget), multiply(r, q, budget), budget, -1)
            product = multiply(q, s, budget)
            # Q[X] has no zero divisors. A nonzero D*Q can be specialized
            # over rational integers preserving nonzero, so a valid point
            # witnesses inequality as well as definedness.
            nonzero = multiply(d, product, budget) if d else product
            if not nonzero:
                raise ValueError("nonzero polynomial product invariant failed")
            point = witness(nonzero, names, budget)
            pv, qv, rv, sv = [direct(node, point, budget) for node in nodes]
            if not qv or not sv:
                raise ValueError("domain witness denominators are zero")
            budget.operation()
            lhs = budget.bounded(pv / qv)
            budget.operation()
            rhs = budget.bounded(rv / sv)
            if (lhs != rhs) != bool(d):
                raise ValueError("cross-difference and direct witness disagree")
            result.update(
                operand_terms={k: terms(poly, names) for k, poly in zip(
                    ("left_numerator", "left_denominator", "right_numerator", "right_denominator"), polynomials)},
                cross_difference_terms=terms(d, names), denominator_product_terms=terms(product, names),
                domain_witness={"assignment": {k: wire(v) for k, v in point.items()},
                                "left_numerator": wire(pv), "left_denominator": wire(qv),
                                "right_numerator": wire(rv), "right_denominator": wire(sv),
                                "left_value": wire(lhs), "right_value": wire(rhs)},
                common_domain_nonempty_established=True, rational_function_identity_established=not bool(d),
                status="REJECTED" if d else "ACCEPTED",
            )
    except ResourceLimit as exc:
        result["reason"] = str(exc)
    result["arithmetic_operations"] = budget.operations
    if len(encoded(result)) + 1 > MAX_REPORT:
        result.update(operand_terms=None, cross_difference_terms=None, denominator_product_terms=None,
                      domain_witness=None, reason="report_limit", status="INCONCLUSIVE",
                      common_domain_nonempty_established=False, rational_function_identity_established=False)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assertion", type=Path)
    parser.add_argument("--input-sha256", required=True)
    parser.add_argument("--schema-sha256", required=True)
    parser.add_argument("--expect-status", required=True, choices=("ACCEPTED", "REJECTED", "INCONCLUSIVE"))
    parser.add_argument("--compare-report", type=Path)
    parser.add_argument("--report-sha256")
    args = parser.parse_args(argv)
    try:
        if (args.compare_report is None) != (args.report_sha256 is None):
            raise ValueError("saved report requires independent raw digest")
        raw = pinned_bytes(args.assertion, args.input_sha256, MAX_INPUT)
        schema = pinned_bytes(FUNCTION_SCHEMA, args.schema_sha256, MAX_INPUT)
        result = verify(raw, schema)
        if result["status"] != args.expect_status:
            raise ValueError("actual rational-function identity outcome differs from independent expectation")
        output = encoded(result) + b"\n"
        if len(output) > MAX_REPORT:
            raise ValueError("rational-function identity report size limit")
        if args.compare_report is not None and pinned_bytes(args.compare_report, args.report_sha256, MAX_REPORT) != output:
            raise ValueError("saved rational-function identity report differs from independently recomputed bytes")
    except ValidationError:
        parser.error("rational-function identity schema validation failed")
    except (OSError, ValueError, TypeError, KeyError, RecursionError) as exc:
        parser.error(f"rational-function identity check failed: {exc}")
    sys.stdout.buffer.write(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
