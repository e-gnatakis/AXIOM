"""Synthesize bounded exact affine implication evidence and verify it independently."""
import argparse
from dataclasses import dataclass
from fractions import Fraction
import os
import tempfile
from pathlib import Path
import sys

from jsonschema import ValidationError

from axiom.exact import digest, encoded
from axiom.exact_cli import load_json
from axiom.linear_implication import (
    ASSERTION_SCHEMA, EVIDENCE_SCHEMA, EVIDENCE_FORMAT, DOMAIN, affine,
    evaluate as direct_evaluate, verify as check_assertion, verify as verify_evidence,
)
from axiom.plan_receipt import pinned_bytes
from axiom.polynomial_identity import Budget, ResourceLimit, MAX_INPUT, MAX_REPORT
from axiom.rational_check import wire

FORMAT = "AXIOM-LINEAR-IMPLICATION-SYNTHESIS/0.1"
MAX_VARIABLES = 3
MAX_PREMISES = 6
MAX_ROWS = 128
MAX_LITERAL = 10**9


@dataclass(frozen=True)
class Row:
    coefficients: tuple
    strict: bool
    provenance: tuple


def divided(a, b, budget):
    budget.operation()
    return budget.bounded(a / b)


def weighted(a, b, x, y, budget):
    return tuple(budget.add(budget.multiply(a, u), budget.multiply(b, v)) for u, v in zip(x, y))


def contradiction(rows):
    for row in rows:
        c = row.coefficients[0]
        if not any(row.coefficients[1:]) and (c < 0 or (c == 0 and row.strict)):
            return row
    return None


def project(rows, budget):
    positive = [r for r in rows if r.coefficients[-1] > 0]
    negative = [r for r in rows if r.coefficients[-1] < 0]
    zero = [r for r in rows if r.coefficients[-1] == 0]
    count = len(zero) + len(positive) * len(negative)
    # Check before allocating any projected rows. No heuristic dropping of
    # constraints or unsafe conclusion from incomplete search.
    if count > MAX_ROWS:
        raise ResourceLimit("row_limit")
    out = [Row(r.coefficients[:-1], r.strict, r.provenance) for r in zero]
    for p in positive:
        for n in negative:
            a = -n.coefficients[-1]
            b = p.coefficients[-1]
            out.append(Row(weighted(a, b, p.coefficients[:-1], n.coefficients[:-1], budget),
                           p.strict or n.strict,
                           weighted(a, b, p.provenance, n.provenance, budget)))
    return out


def reconstruct(rows, point, budget):
    lower = upper = None
    lower_strict = upper_strict = False
    for row in rows:
        a = row.coefficients[-1]
        rest = direct_evaluate(row.coefficients[:-1], point, budget)
        if not a:
            if rest < 0 or (not rest and row.strict):
                raise ValueError("projected feasible point violates zero-coefficient row")
            continue
        endpoint = divided(-rest, a, budget)
        if a > 0:
            if lower is None or endpoint > lower:
                lower, lower_strict = endpoint, row.strict
            elif endpoint == lower:
                lower_strict = lower_strict or row.strict
        else:
            if upper is None or endpoint < upper:
                upper, upper_strict = endpoint, row.strict
            elif endpoint == upper:
                upper_strict = upper_strict or row.strict
    if lower is not None and upper is not None:
        if lower > upper or (lower == upper and (lower_strict or upper_strict)):
            raise ValueError("projected interval is infeasible during reconstruction")
        if lower == upper:
            return lower
        return divided(budget.add(lower, upper), Fraction(2), budget)
    if lower is not None:
        return budget.add(lower, Fraction(1)) if lower_strict else lower
    if upper is not None:
        return budget.add(upper, Fraction(-1)) if upper_strict else upper
    return Fraction(0)


def solve(vectors, strict, width, budget, stats):
    """Exact elimination, with nonnegative provenance and direct witness check."""
    count = len(vectors)
    if count > MAX_ROWS:
        raise ResourceLimit("row_limit")
    original = [Row(v, s, tuple(Fraction(int(j == i)) for j in range(count)))
                for i, (v, s) in enumerate(zip(vectors, strict))]
    rows = original
    stages = []
    stats["peak_rows"] = max(stats["peak_rows"], len(rows))
    for _ in range(width):
        bad = contradiction(rows)
        if bad is not None:
            return None, bad
        stages.append(rows)
        rows = project(rows, budget)
        stats["peak_rows"] = max(stats["peak_rows"], len(rows))
    bad = contradiction(rows)
    if bad is not None:
        return None, bad
    point = ()
    for stage in reversed(stages):
        point = (*point, reconstruct(stage, point, budget))
    # Independently evaluate all ORIGINAL rows, not projected bounds. Strict
    # rows require positive value, including exactly-zero boundary rejection.
    for row in original:
        value = direct_evaluate(row.coefficients, point, budget)
        if value < 0 or (not value and row.strict):
            raise ValueError("reconstructed assignment fails original inequalities")
    return point, None


def literal(value):
    if abs(value.numerator) > MAX_LITERAL or value.denominator > MAX_LITERAL:
        raise ResourceLimit("evidence_literal_limit")
    return wire(value)


def make_evidence(raw, names, point, weights=None, slack=None):
    evidence = {"format": EVIDENCE_FORMAT, "assertion_sha256": digest(raw),
                "kind": "counterexample" if weights is None else "nonnegative_combination",
                "assignment": {n: literal(x) for n, x in zip(names, point)}}
    if weights is not None:
        evidence.update(weights=[literal(w) for w in weights], slack=literal(slack))
    return evidence


def synthesize(raw, schema, evidence_schema):
    # The existing verifier validates the complete source language first.
    # This never infers a claim from an unknown input, and keeps its wider
    # 8-variable/16-premise profile backward compatible.
    check_assertion(raw, schema, None, evidence_schema)
    document = load_json(raw)
    names = document["variables"]
    premises = tuple(affine(node, names) for node in document["premises"])
    conclusion = affine(document["conclusion"], names)
    result = {"format": FORMAT, "claim_id": document["claim_id"], "domain": DOMAIN,
              "assertion_sha256": digest(raw), "assertion_schema_sha256": digest(schema),
              "evidence_schema_sha256": digest(evidence_schema), "variables": names,
              "status": "INCONCLUSIVE", "reason": None, "evidence": None, "evidence_sha256": None,
              "verification_report": None, "verification_report_sha256": None,
              "implication_established": False, "nonvacuity_established": False,
              "solver_completeness_claimed": False, "scientific_truth_established": False,
              "canonical_promotion_authorized": False, "producer_authenticated": False}
    stats = {"peak_rows": 0}
    budget = Budget()
    if len(names) > MAX_VARIABLES or len(premises) > MAX_PREMISES:
        result["reason"] = "unsupported_synthesis_dimensions"
    else:
        try:
            feasible, _ = solve(premises, (False,) * len(premises), len(names), budget, stats)
            if feasible is None:
                # Deliberately do not infer a proof of the original implication
                # from inconsistent premises.
                result["reason"] = "no_nonvacuous_premise_witness"
            else:
                point, bad = solve((*premises, tuple(-x for x in conclusion)),
                                   (*((False,) * len(premises)), True), len(names), budget, stats)
                if point is not None:
                    evidence = make_evidence(raw, names, point)
                    expected = "REJECTED"
                else:
                    if bad is None or any(bad.coefficients[1:]) or not (
                            bad.coefficients[0] < 0 or (bad.coefficients[0] == 0 and bad.strict)):
                        raise ValueError("missing exact contradiction row")
                    if len(bad.provenance) != len(premises) + 1 or any(w < 0 for w in bad.provenance):
                        raise ValueError("invalid nonnegative elimination provenance")
                    alpha = bad.provenance[-1]
                    if alpha <= 0:
                        raise ValueError("contradiction lacks positive strict-goal multiplier despite feasible premises")
                    weights = tuple(divided(w, alpha, budget) for w in bad.provenance[:-1])
                    slack = divided(-bad.coefficients[0], alpha, budget)
                    evidence = make_evidence(raw, names, feasible, weights, slack)
                    expected = "ACCEPTED"
                evidence_raw = encoded(evidence) + b"\n"
                # Mandatory separate actual verification using the existing
                # evidence checker, not elimination status or claimed witness.
                verified = verify_evidence(raw, schema, evidence_raw, evidence_schema)
                if (verified["status"] != expected or not verified.get("nonvacuity_established")
                        or verified.get("implication_established") is not (expected == "ACCEPTED")
                        or verified.get("assertion_sha256") != digest(raw)
                        or verified.get("assertion_schema_sha256") != digest(schema)
                        or verified.get("evidence_sha256") != digest(evidence_raw)
                        or verified.get("evidence_schema_sha256") != digest(evidence_schema)):
                    result["reason"] = "independent_evidence_verification_not_decisive"
                else:
                    result.update(status=expected, evidence=evidence, evidence_sha256=digest(evidence_raw),
                                  verification_report=verified, verification_report_sha256=digest(encoded(verified)+b"\n"),
                                  implication_established=expected=="ACCEPTED", nonvacuity_established=True)
        except ResourceLimit as exc:
            result["reason"] = str(exc)
    result.update(synthesis_arithmetic_operations=budget.operations, peak_projected_rows=stats["peak_rows"])
    if len(encoded(result)) + 1 > MAX_REPORT:
        result.update(status="INCONCLUSIVE", reason="report_limit", evidence=None, evidence_sha256=None,
                      verification_report=None, verification_report_sha256=None,
                      implication_established=False, nonvacuity_established=False)
    return result


def publish_evidence(path, data):
    """Atomically publish complete canonical evidence; do not overwrite."""
    temporary = None
    try:
        # Stage privately in the caller's selected parent so the final hard
        # link can be atomically created only if the destination does not exist.
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".axiom-evidence-", delete=False) as file:
            temporary = Path(file.name)
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        os.link(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assertion", type=Path)
    parser.add_argument("--input-sha256", required=True)
    parser.add_argument("--schema-sha256", required=True)
    parser.add_argument("--evidence-schema-sha256", required=True)
    parser.add_argument("--expect-status", required=True, choices=("ACCEPTED", "REJECTED", "INCONCLUSIVE"))
    parser.add_argument("--evidence-output", type=Path, help="write standalone evidence only for a decisive result; never overwrite")
    parser.add_argument("--compare-report", type=Path)
    parser.add_argument("--report-sha256")
    args = parser.parse_args(argv)
    try:
        if (args.compare_report is None) != (args.report_sha256 is None):
            raise ValueError("saved report requires independent raw digest")
        raw = pinned_bytes(args.assertion, args.input_sha256, MAX_INPUT)
        schema = pinned_bytes(ASSERTION_SCHEMA, args.schema_sha256, MAX_INPUT)
        evidence_schema = pinned_bytes(EVIDENCE_SCHEMA, args.evidence_schema_sha256, MAX_INPUT)
        result = synthesize(raw, schema, evidence_schema)
        if result["status"] != args.expect_status:
            raise ValueError("synthesis outcome differs from independent expectation")
        output = encoded(result) + b"\n"
        if len(output) > MAX_REPORT:
            raise ValueError("synthesis result exceeds report size limit")
        if args.compare_report is not None and pinned_bytes(args.compare_report, args.report_sha256, MAX_REPORT) != output:
            raise ValueError("saved synthesis report differs from independently recomputed bytes")
        if args.evidence_output is not None and result["evidence"] is not None:
            publish_evidence(args.evidence_output, encoded(result["evidence"]) + b"\n")
    except ValidationError:
        parser.error("linear synthesis assertion or evidence schema validation failed")
    except (OSError, ValueError, TypeError, KeyError, RecursionError) as exc:
        parser.error(f"linear synthesis failed: {exc}")
    sys.stdout.buffer.write(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
