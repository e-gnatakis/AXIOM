"""Synthesize bounded propositional evidence and independently verify it."""
import argparse
from pathlib import Path
import sys

from jsonschema import ValidationError

from axiom.exact import digest, encoded
from axiom.linear_synthesis import publish_evidence
from axiom.plan_receipt import pinned_bytes
from axiom.resolution import (
    ASSERTION_SCHEMA, EVIDENCE_SCHEMA, EVIDENCE_FORMAT, DOMAIN, MAX_INPUT, MAX_REPORT,
    prepare, verify as verify_evidence,
)

FORMAT = "AXIOM-CNF-UNSAT-SYNTHESIS/0.1"
MAX_VARIABLES = 8
MAX_SOURCE_CLAUSES = 24
MAX_ACTIVE = 128
MAX_PAIRS = 512
MAX_DERIVED_STEPS = 512
MAX_LITERAL_OPERATIONS = 65536


class SynthesisLimit(ValueError):
    pass


class Budget:
    def __init__(self):
        self.literal_operations = 0
        self.pairs = 0
        self.peak_active = 0

    def charge(self, count):
        if self.literal_operations + count > MAX_LITERAL_OPERATIONS:
            raise SynthesisLimit("literal_operation_limit")
        self.literal_operations += count

    def reserve_pairs(self, count):
        # Before any resolvent construction for the current stage.
        if self.pairs + count > MAX_PAIRS:
            raise SynthesisLimit("pair_limit")

    def add_active(self, active, clause, ref):
        if clause not in active:
            if len(active) >= MAX_ACTIVE:
                raise SynthesisLimit("active_clause_limit")
            active[clause] = ref
            self.peak_active = max(self.peak_active, len(active))


def tautological(literals):
    # Caller charges the bounded clause scan before constructing this set.
    signed = set(literals)
    return any(-lit in signed for lit in signed)


def proof_evidence(raw, steps, conclusion):
    return {"format": EVIDENCE_FORMAT, "assertion_sha256": digest(raw),
            "kind": "resolution_proof", "steps": steps, "conclusion": conclusion}


def assignment_evidence(raw, names, values):
    return {"format": EVIDENCE_FORMAT, "assertion_sha256": digest(raw),
            "kind": "satisfying_assignment", "assignment": {name: values[i] for i, name in enumerate(names, 1)}}


def reconstruct(stages, budget):
    """Recover every eliminated variable from its full retained pre-stage CNF."""
    values = {}
    for pivot, clauses in reversed(stages):
        forced = None
        for literals in clauses:
            budget.charge(len(literals))
            other_satisfied = False
            direction = None
            for lit in literals:
                if abs(lit) == pivot:
                    if direction is not None:
                        raise ValueError("tautology unexpectedly survived projection")
                    direction = lit > 0
                else:
                    if abs(lit) not in values:
                        raise ValueError("unassigned earlier variable survived projection")
                    if values[abs(lit)] == (lit > 0):
                        other_satisfied = True
            if other_satisfied:
                continue
            if direction is None:
                raise ValueError("reconstructed suffix violates retained source clause")
            if forced is not None and forced != direction:
                raise ValueError("contradictory pivot requirements in projected SAT reconstruction")
            forced = direction
        values[pivot] = False if forced is None else forced
    return values


def search(raw, names, clauses, budget):
    """Davis–Putnam exact projection; every emitted decisive result needs replay."""
    active = {}
    known = {}
    used_ids = set(clauses)
    steps = []
    next_id = 0

    def derived_id():
        nonlocal next_id
        while True:
            candidate = "dp" + str(next_id)
            next_id += 1
            if candidate not in used_ids:
                used_ids.add(candidate)
                return candidate

    for ref, literals in clauses.items():
        budget.charge(len(literals))
        if not literals:
            # All source syntax was prevalidated by the independent parser.
            return proof_evidence(raw, [], ref), "ACCEPTED"
        if tautological(literals):
            continue  # logically true, not a proof of UNSAT
        if literals not in active:
            budget.add_active(active, literals, ref)
            known[literals] = ref
    stages = []
    for pivot, name in enumerate(names, 1):
        stages.append((pivot, tuple(active)))
        positive = []
        negative = []
        projected = {}
        for literals, ref in active.items():
            budget.charge(2 * len(literals))
            if pivot in literals:
                positive.append((literals, ref))
            elif -pivot in literals:
                negative.append((literals, ref))
            else:
                budget.add_active(projected, literals, ref)
        budget.reserve_pairs(len(positive) * len(negative))
        for left, left_ref in positive:
            for right, right_ref in negative:
                # The result cannot exceed twice the number of declared
                # variables. Charge a conservative bound before allocation.
                budget.charge(len(left) + len(right) + 2 * len(names))
                budget.pairs += 1
                resolvent = tuple(sorted((set(left) - {pivot}) | (set(right) - {-pivot})))
                if tautological(resolvent):
                    continue
                if resolvent in projected:
                    continue
                if resolvent and len(projected) >= MAX_ACTIVE:
                    raise SynthesisLimit("active_clause_limit")
                if resolvent in known:
                    ref = known[resolvent]
                else:
                    if len(steps) >= MAX_DERIVED_STEPS:
                        raise SynthesisLimit("derived_step_limit")
                    ref = derived_id()
                    steps.append({"id": ref, "left": left_ref, "right": right_ref,
                                  "pivot": name, "resolvent": list(resolvent)})
                    known[resolvent] = ref
                if not resolvent:
                    return proof_evidence(raw, steps, ref), "ACCEPTED"
                budget.add_active(projected, resolvent, ref)
        active = projected
    if active:
        # A nonempty literal clause cannot remain after eliminating every
        # declared variable; fail closed rather than invent a SAT witness.
        raise ValueError("unexpected retained CNF after full elimination")
    values = reconstruct(stages, budget)
    if set(values) != set(range(1, len(names)+1)):
        raise ValueError("incomplete reconstructed total assignment")
    return assignment_evidence(raw, names, values), "REJECTED"


def synthesize(raw, schema, evidence_schema):
    document, names, clauses = prepare(raw, schema)
    if not 0 < len(evidence_schema) <= MAX_INPUT:
        raise ValueError("evidence schema size limit")
    result = {"format": FORMAT, "claim_id": document["claim_id"], "domain": DOMAIN,
              "variables": names, "assertion_sha256": digest(raw), "assertion_schema_sha256": digest(schema),
              "evidence_schema_sha256": digest(evidence_schema), "source_clause_count": len(clauses),
              "status": "INCONCLUSIVE", "reason": None, "evidence": None, "evidence_sha256": None,
              "verification_report": None, "verification_report_sha256": None,
              "unsatisfiability_established": False, "satisfiability_established": False,
              "solver_completeness_claimed": False, "scientific_truth_established": False,
              "producer_authenticated": False, "canonical_promotion_authorized": False}
    budget = Budget()
    if len(names) > MAX_VARIABLES or len(clauses) > MAX_SOURCE_CLAUSES:
        result["reason"] = "unsupported_synthesis_dimensions"
    else:
        try:
            evidence, expected = search(raw, names, clauses, budget)
            evidence_raw = encoded(evidence) + b"\n"
            if len(evidence_raw) > MAX_INPUT:
                raise SynthesisLimit("evidence_size_limit")
            # Actual independent #58 verifier. The projection's result alone
            # never authorizes proof or refutation.
            verified = verify_evidence(raw, schema, evidence_raw, evidence_schema)
            if (verified["status"] != expected
                    or verified.get("unsatisfiability_established") is not (expected == "ACCEPTED")
                    or verified.get("satisfiability_established") is not (expected == "REJECTED")
                    or verified.get("assertion_sha256") != digest(raw)
                    or verified.get("assertion_schema_sha256") != digest(schema)
                    or verified.get("evidence_sha256") != digest(evidence_raw)
                    or verified.get("evidence_schema_sha256") != digest(evidence_schema)):
                result["reason"] = "independent_evidence_verification_not_decisive"
            else:
                result.update(status=expected, evidence=evidence, evidence_sha256=digest(evidence_raw),
                              verification_report=verified, verification_report_sha256=digest(encoded(verified)+b"\n"),
                              unsatisfiability_established=expected=="ACCEPTED", satisfiability_established=expected=="REJECTED")
        except SynthesisLimit as exc:
            result["reason"] = str(exc)
    result.update(synthesis_literal_operations=budget.literal_operations, parent_pairs_examined=budget.pairs,
                  peak_active_clauses=budget.peak_active)
    if len(encoded(result)) + 1 > MAX_REPORT:
        result.update(status="INCONCLUSIVE", reason="report_limit", evidence=None, evidence_sha256=None,
                      verification_report=None, verification_report_sha256=None,
                      unsatisfiability_established=False, satisfiability_established=False)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assertion", type=Path)
    parser.add_argument("--input-sha256", required=True)
    parser.add_argument("--schema-sha256", required=True)
    parser.add_argument("--evidence-schema-sha256", required=True)
    parser.add_argument("--expect-status", required=True, choices=("ACCEPTED", "REJECTED", "INCONCLUSIVE"))
    parser.add_argument("--evidence-output", type=Path, help="publish complete decisive evidence; never overwrite")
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
            raise ValueError("synthesis report size limit")
        if args.compare_report is not None and pinned_bytes(args.compare_report, args.report_sha256, MAX_REPORT) != output:
            raise ValueError("saved resolution synthesis report differs from independently recomputed bytes")
        if args.evidence_output is not None and result["evidence"] is not None:
            publish_evidence(args.evidence_output, encoded(result["evidence"])+b"\n")
    except ValidationError:
        parser.error("CNF UNSAT assertion or evidence schema validation failed")
    except (OSError, ValueError, TypeError, KeyError, RecursionError) as exc:
        parser.error(f"resolution synthesis failed: {exc}")
    sys.stdout.buffer.write(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
