"""Exhaustively check a pinned assertion over an explicit finite rational grid."""
import argparse
from fractions import Fraction
from itertools import product
import json
from math import gcd
import operator
from pathlib import Path
import re

from jsonschema import Draft202012Validator, ValidationError

from axiom import __version__
from axiom.exact import digest, encoded
from axiom.exact_cli import load_json, _read_local
from axiom.safe_read import open_regular
from axiom.validate import SCHEMA_PATH

FORMAT = "AXIOM-FINITE-RATIONAL-ASSERTION/0.1"
RESULT_FORMAT = "AXIOM-FINITE-RATIONAL-RESULT/0.1"
RATIONAL_SCHEMA = SCHEMA_PATH.with_name("finite-rational-assertion-0.1.schema.json")
MAX_INPUT = 256 * 1024
MAX_ASSIGNMENTS = 10_000
OPS = {"eq": operator.eq, "ne": operator.ne, "lt": operator.lt,
       "le": operator.le, "gt": operator.gt, "ge": operator.ge}


def rational(raw):
    """Reject alternate representations instead of silently normalizing input."""
    n, d = raw["num"], raw["den"]
    if type(n) is not int or type(d) is not int or d <= 0 or gcd(n, d) != 1:
        raise ValueError("expected reduced rational with integer numerator and positive denominator")
    return Fraction(n, d)


def wire(value):
    return {"num": value.numerator, "den": value.denominator}


def prepare(raw, schema_raw=None):
    if schema_raw is None:
        schema_raw = RATIONAL_SCHEMA.read_bytes()
    doc = load_json(raw)
    Draft202012Validator(load_json(schema_raw)).validate(doc)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]*", doc["claim_id"]):
        raise ValueError("invalid claim identifier")
    names = []
    grids = []
    domain_count = 1
    for var in doc["variables"]:
        name = var["name"]
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", name) or name in names:
            raise ValueError("expected distinct valid variable names")
        names.append(name)
        low, high, step = (rational(var[k]) for k in ("min", "max", "step"))
        if low > high or step <= 0:
            raise ValueError("expected ordered grid bounds and positive step")
        distance = (high - low) / step
        if distance.denominator != 1:
            raise ValueError("upper grid endpoint is not aligned to the step")
        count = distance.numerator + 1
        domain_count *= count
        if domain_count > MAX_ASSIGNMENTS:
            raise ValueError("finite rational grid exceeds 10000 assignments")
        grids.append((low, step, count))
    # All endpoints and total cardinality checked before allocating any grid.
    domains = [tuple(low + step * i for i in range(count)) for low, step, count in grids]
    index = {name: i for i, name in enumerate(names)}

    def compile_constraint(constraint):
        terms = []
        for name, coefficient in constraint["terms"].items():
            value = rational(coefficient)
            if name not in index or not value:
                raise ValueError("expected declared variable with nonzero reduced coefficient")
            terms.append((index[name], value))
        return terms, OPS[constraint["op"]], rational(constraint["rhs"])

    assumptions = [compile_constraint(a) for a in doc["assumptions"]]
    conclusion = compile_constraint(doc["conclusion"])
    return doc["claim_id"], names, domains, domain_count, assumptions, conclusion, digest(schema_raw)


def evaluate(constraint, values):
    terms, comparison, rhs = constraint
    lhs = sum((coefficient * values[index] for index, coefficient in terms), Fraction(0))
    return lhs, comparison(lhs, rhs)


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
    claim_id, names, domains, domain_count, assumptions, conclusion, schema_digest = prepare(raw, schema_raw)
    applicable = satisfying = violating = 0
    counterexample = None
    for values in product(*domains):
        assumption_results = [evaluate(a, values) for a in assumptions]
        if not all(ok for _, ok in assumption_results):
            continue
        applicable += 1
        lhs, holds = evaluate(conclusion, values)
        if holds:
            satisfying += 1
        else:
            violating += 1
            if counterexample is None:
                counterexample = {"assignment": {k: wire(v) for k, v in zip(names, values)},
                                  "assumption_lhs": [wire(value) for value, _ in assumption_results],
                                  "conclusion_lhs": wire(lhs)}
    status = "REJECTED" if violating else "ACCEPTED" if applicable else "INCONCLUSIVE"
    if expect_status is not None and expect_status != status:
        raise ValueError("actual rational outcome differs from independent expected status")
    return {
        "format": RESULT_FORMAT,
        "claim_id": claim_id,
        "assertion_sha256": pin,
        "schema_sha256": schema_digest,
        "backend": {"name": "AXIOM finite rational grid enumeration", "version": "0.1",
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
    except (OSError, ValueError, TypeError, KeyError, RecursionError) as exc:
        parser.error(f"finite rational check failed: {exc}")
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
