"""Exhaustively check a pinned, bounded finite-integer universal assertion."""
import argparse
from itertools import product
import json
import operator
from pathlib import Path
import re

from jsonschema import Draft202012Validator, ValidationError

from axiom import __version__
from axiom.exact import digest, encoded
from axiom.exact_cli import load_json, _read_local
from axiom.safe_read import open_regular
from axiom.validate import SCHEMA_PATH

FORMAT = "AXIOM-FINITE-ASSERTION/0.1"
RESULT_FORMAT = "AXIOM-FINITE-RESULT/0.1"
FINITE_SCHEMA = SCHEMA_PATH.with_name("finite-assertion-0.1.schema.json")
MAX_INPUT = 256 * 1024
MAX_ASSIGNMENTS = 10_000
OPS = {"eq": operator.eq, "ne": operator.ne, "lt": operator.lt,
       "le": operator.le, "gt": operator.gt, "ge": operator.ge}


def validate_assertion(raw, schema_raw=None):
    if schema_raw is None:
        schema_raw = FINITE_SCHEMA.read_bytes()
    schema = load_json(schema_raw)
    doc = load_json(raw)
    Draft202012Validator(schema).validate(doc)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]*", doc["claim_id"]):
        raise ValueError("invalid claim identifier")
    names = []
    domain_count = 1
    for var in doc["variables"]:
        name = var["name"]
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", name) or name in names:
            raise ValueError("expected unique valid variable names")
        names.append(name)
        low, high = var["min"], var["max"]
        if type(low) is not int or type(high) is not int or low > high:
            raise ValueError("expected ordered JSON integer domain bounds")
        domain_count *= high - low + 1
        if domain_count > MAX_ASSIGNMENTS:
            raise ValueError("finite domain exceeds 10000 assignments")
    for constraint in [*doc["assumptions"], doc["conclusion"]]:
        if (type(constraint["rhs"]) is not int or
                any(k not in names or type(v) is not int for k, v in constraint["terms"].items())):
            raise ValueError("expected declared variables with JSON integer coefficients and RHS")
    return doc, domain_count, digest(schema_raw)


def lhs(constraint, assignment):
    return sum(coefficient * assignment[var] for var, coefficient in constraint["terms"].items())


def check_assertion(path, pin, expect_status=None):
    if not re.fullmatch(r"[a-f0-9]{64}", pin):
        raise ValueError("expected lowercase SHA-256 assertion pin")
    with open_regular(path) as stream:
        raw = stream.read(MAX_INPUT + 1)
    return check_assertion_bytes(raw, pin, expect_status)


def check_assertion_bytes(raw, pin, expect_status=None, *, schema_raw=None):
    """Same native checker on already obtained bytes; optional trusted schema bytes."""
    if not re.fullmatch(r"[a-f0-9]{64}", pin):
        raise ValueError("expected lowercase SHA-256 assertion pin")
    if len(raw) > MAX_INPUT:
        raise ValueError("assertion exceeds local size limit")
    if digest(raw) != pin:
        raise ValueError("assertion digest differs from independent pin")
    doc, domain_count, schema_digest = validate_assertion(raw, schema_raw)
    names = [var["name"] for var in doc["variables"]]
    domains = [range(var["min"], var["max"] + 1) for var in doc["variables"]]
    applicable = satisfying = violating = 0
    counterexample = None
    for values in product(*domains):
        assignment = dict(zip(names, values))
        assumption_lhs = [lhs(a, assignment) for a in doc["assumptions"]]
        if not all(OPS[a["op"]](value, a["rhs"]) for a, value in zip(doc["assumptions"], assumption_lhs)):
            continue
        applicable += 1
        conclusion = doc["conclusion"]
        conclusion_lhs = lhs(conclusion, assignment)
        if OPS[conclusion["op"]](conclusion_lhs, conclusion["rhs"]):
            satisfying += 1
        else:
            violating += 1
            if counterexample is None:
                counterexample = {"assignment": assignment, "assumption_lhs": assumption_lhs,
                                  "conclusion_lhs": conclusion_lhs}
    status = "REJECTED" if violating else "ACCEPTED" if applicable else "INCONCLUSIVE"
    if expect_status is not None and expect_status != status:
        raise ValueError("actual finite outcome differs from independent expected status")
    return {
        "format": RESULT_FORMAT,
        "claim_id": doc["claim_id"],
        "assertion_sha256": pin,
        "schema_sha256": schema_digest,
        "backend": {"name": "AXIOM finite integer enumeration", "version": "0.1",
                    "producer_version": __version__},
        "status": status,
        "counts": {"domain": domain_count, "applicable": applicable,
                   "satisfying": satisfying, "violating": violating},
        "counterexample": counterexample,
        "formal_assertion_established": status == "ACCEPTED",
        "claim_outcome": None,
        "truth_established": False,
        "producer_authenticated": False,
        "canonical_promotion_authorized": False,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assertion", type=Path)
    parser.add_argument("--input-sha256", required=True, help="independently reviewed exact assertion digest")
    parser.add_argument("--expect-status", choices=("ACCEPTED", "REJECTED", "INCONCLUSIVE"))
    parser.add_argument("--compare-report", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.compare_report is not None and args.expect_status is None:
            raise ValueError("saved replay requires an independent expected status")
        actual = check_assertion(args.assertion, args.input_sha256, args.expect_status)
        if args.compare_report is not None:
            saved = load_json(_read_local(args.compare_report))
            if encoded(saved) != encoded(actual):
                raise ValueError("saved report differs from independently recomputed result")
        output = json.dumps(actual, indent=2, allow_nan=False)
    except ValidationError as exc:
        pointer = "/".join(map(str, exc.absolute_path))
        parser.error(f"assertion schema validation failed at {pointer or '<root>'}")
    except (ValueError, OSError, TypeError, KeyError, RecursionError) as exc:
        parser.error(f"finite assertion check failed: {exc}")
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
