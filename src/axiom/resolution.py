"""Check bounded propositional CNF UNSAT claims with exact resolution or direct assignment."""
import argparse
from pathlib import Path
import re
import sys

from jsonschema import Draft202012Validator, ValidationError

from axiom.exact import digest, encoded
from axiom.exact_cli import load_json
from axiom.plan_receipt import pinned_bytes
from axiom.validate import SCHEMA_PATH

FORMAT = "AXIOM-CNF-UNSAT/0.1"
EVIDENCE_FORMAT = "AXIOM-CNF-UNSAT-EVIDENCE/0.1"
RESULT_FORMAT = "AXIOM-CNF-UNSAT-RESULT/0.1"
DOMAIN = "total_boolean_assignments"
ASSERTION_SCHEMA = SCHEMA_PATH.with_name("cnf-unsat-0.1.schema.json")
EVIDENCE_SCHEMA = SCHEMA_PATH.with_name("cnf-unsat-evidence-0.1.schema.json")
MAX_INPUT = 256 * 1024
MAX_REPORT = 512 * 1024
MAX_VARIABLES = 32
MAX_CLAUSES = 64
MAX_STEPS = 512
MAX_LITERAL_OPERATIONS = 65536
NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,31}")
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,63}")
CLAIM = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,159}")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def clause(value, width):
    """Literal index i is positive variable i or negative its negation.

    Tautological clauses are allowed; duplicates and noncanonical ordering
    are not silently normalized. Empty clause is the false disjunction.
    """
    require(isinstance(value, list) and len(value) <= 2 * width, "invalid bounded clause array")
    require(all(type(lit) is int and 1 <= abs(lit) <= width for lit in value),
            "expected nonzero exact signed declared variable indices")
    require(value == sorted(set(value)), "clause literals must be strictly sorted and unique")
    return tuple(value)


def prepare(raw, schema):
    require(0 < len(raw) <= MAX_INPUT and 0 < len(schema) <= MAX_INPUT, "assertion/schema size limit")
    doc = load_json(raw)
    Draft202012Validator(load_json(schema)).validate(doc)
    require(doc["format"] == FORMAT and doc["domain"] == DOMAIN and CLAIM.fullmatch(doc["claim_id"]),
            "invalid CNF UNSAT assertion identity")
    names = doc["variables"]
    require(1 <= len(names) <= MAX_VARIABLES and all(NAME.fullmatch(n) for n in names)
            and len(set(names)) == len(names), "expected distinct declared Boolean variables")
    require(len(doc["clauses"]) <= MAX_CLAUSES, "source clause limit")
    clauses = {}
    for item in doc["clauses"]:
        key = item["id"]
        require(IDENTIFIER.fullmatch(key) and key not in clauses, "duplicate or invalid source clause identity")
        clauses[key] = clause(item["literals"], len(names))
    return doc, names, clauses


def prepare_evidence(raw, schema, names, clauses, assertion_pin):
    require(0 < len(raw) <= MAX_INPUT and 0 < len(schema) <= MAX_INPUT, "evidence/schema size limit")
    doc = load_json(raw)
    Draft202012Validator(load_json(schema)).validate(doc)
    require(doc["format"] == EVIDENCE_FORMAT and doc["assertion_sha256"] == assertion_pin,
            "evidence assertion identity mismatch")
    if doc["kind"] == "satisfying_assignment":
        assignment = doc["assignment"]
        require(set(assignment) == set(names) and all(type(value) is bool for value in assignment.values()),
                "expected total exact Boolean assignment")
        return doc
    require(len(doc["steps"]) <= MAX_STEPS and IDENTIFIER.fullmatch(doc["conclusion"]), "proof structure limit")
    ids = set(clauses)
    # Validate ALL step syntax and IDs before using any partial proof,
    # including steps after a claimed empty-clause conclusion.
    for step in doc["steps"]:
        require(IDENTIFIER.fullmatch(step["id"]) and step["id"] not in ids
                and IDENTIFIER.fullmatch(step["left"]) and IDENTIFIER.fullmatch(step["right"]),
                "duplicate, collided or invalid proof step identity/reference syntax")
        ids.add(step["id"])
        require(step["pivot"] in names, "proof pivot is not a declared Boolean variable")
        clause(step["resolvent"], len(names))
    return doc


def verify(raw, schema, evidence_raw, evidence_schema):
    require(0 < len(evidence_schema) <= MAX_INPUT, "evidence schema size limit")
    document, names, clauses = prepare(raw, schema)
    evidence = None if evidence_raw is None else prepare_evidence(evidence_raw, evidence_schema, names, clauses, digest(raw))
    result = {"format": RESULT_FORMAT, "claim_id": document["claim_id"], "domain": DOMAIN,
              "variables": names, "assertion_sha256": digest(raw), "assertion_schema_sha256": digest(schema),
              "evidence_sha256": None if evidence_raw is None else digest(evidence_raw),
              "evidence_schema_sha256": digest(evidence_schema), "evidence_kind": None if evidence is None else evidence["kind"],
              "source_clause_count": len(clauses), "status": "INCONCLUSIVE", "reason": "no_evidence" if evidence is None else None,
              "unsatisfiability_established": False, "satisfiability_established": False,
              "verified_proof": None, "satisfying_assignment": None, "literal_operations": 0,
              "solver_completeness_claimed": False, "scientific_truth_established": False,
              "producer_authenticated": False, "canonical_promotion_authorized": False}
    if evidence is None:
        return result
    operations = 0
    if evidence["kind"] == "satisfying_assignment":
        assignment = evidence["assignment"]
        values = [assignment[name] for name in names]
        satisfied = 0
        for literals in clauses.values():
            if operations + len(literals) > MAX_LITERAL_OPERATIONS:
                result["reason"] = "literal_operation_limit"
                break
            operations += len(literals)
            # Direct original clause semantics. Some positive literal must be
            # true; empty source CNF is true, empty source clause is false.
            if any(values[abs(lit) - 1] == (lit > 0) for lit in literals):
                satisfied += 1
        else:
            if satisfied == len(clauses):
                result.update(status="REJECTED", satisfiability_established=True,
                              satisfying_assignment={"assignment": assignment, "satisfied_clause_count": satisfied})
            else:
                result["reason"] = "assignment_does_not_satisfy_all_source_clauses"
    else:
        checked = dict(clauses)
        for step in evidence["steps"]:
            left = checked.get(step["left"])
            right = checked.get(step["right"])
            if left is None or right is None:
                result["reason"] = "unknown_or_forward_reference"
                break
            if step["left"] == step["right"]:
                result["reason"] = "resolution_requires_distinct_parent_references"
                break
            pivot = names.index(step["pivot"]) + 1
            actual_size = len(left) + len(right) + len(step["resolvent"])
            if operations + actual_size > MAX_LITERAL_OPERATIONS:
                result["reason"] = "literal_operation_limit"
                break
            operations += actual_size
            # Explicit orientation makes a resolution with a tautological
            # parent unambiguous: remove only +pivot from left and -pivot
            # from right, retaining all other literals including opposites.
            if pivot not in left or -pivot not in right:
                result["reason"] = "declared_pivot_not_complementary_in_orientation"
                break
            actual = tuple(sorted((set(left) - {pivot}) | (set(right) - {-pivot})))
            if actual != tuple(step["resolvent"]):
                result["reason"] = "declared_resolvent_differs_from_exact_resolution"
                break
            checked[step["id"]] = actual
        else:
            final = checked.get(evidence["conclusion"])
            if final == ():
                result.update(status="ACCEPTED", unsatisfiability_established=True,
                              verified_proof={"conclusion_ref": evidence["conclusion"], "empty_clause": [],
                                              "steps_checked": len(evidence["steps"])})
            else:
                result["reason"] = "proof_conclusion_not_a_checked_empty_clause"
    result["literal_operations"] = operations
    if len(encoded(result)) + 1 > MAX_REPORT:
        result.update(status="INCONCLUSIVE", reason="report_limit", unsatisfiability_established=False,
                      satisfiability_established=False, verified_proof=None, satisfying_assignment=None)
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
        require((args.evidence is None) == (args.evidence_sha256 is None), "evidence requires independent raw digest")
        require((args.compare_report is None) == (args.report_sha256 is None), "saved report requires independent raw digest")
        raw = pinned_bytes(args.assertion, args.input_sha256, MAX_INPUT)
        schema = pinned_bytes(ASSERTION_SCHEMA, args.schema_sha256, MAX_INPUT)
        evidence_schema = pinned_bytes(EVIDENCE_SCHEMA, args.evidence_schema_sha256, MAX_INPUT)
        evidence = None if args.evidence is None else pinned_bytes(args.evidence, args.evidence_sha256, MAX_INPUT)
        result = verify(raw, schema, evidence, evidence_schema)
        require(result["status"] == args.expect_status, "resolution outcome differs from independent expectation")
        output = encoded(result) + b"\n"
        require(len(output) <= MAX_REPORT, "resolution report size limit")
        if args.compare_report is not None:
            require(pinned_bytes(args.compare_report, args.report_sha256, MAX_REPORT) == output,
                    "saved resolution report differs from independently recomputed bytes")
    except ValidationError:
        parser.error("CNF UNSAT assertion or evidence schema validation failed")
    except (OSError, ValueError, TypeError, KeyError, RecursionError) as exc:
        parser.error(f"resolution check failed: {exc}")
    sys.stdout.buffer.write(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
