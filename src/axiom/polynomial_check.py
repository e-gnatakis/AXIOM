"""Exhaustively check pinned bounded polynomial assertions on a finite rational grid."""
import argparse
from fractions import Fraction
from itertools import product
import json
from pathlib import Path
import re

from jsonschema import Draft202012Validator, ValidationError

from axiom import __version__
from axiom.exact import digest, encoded
from axiom.exact_cli import load_json, _read_local
from axiom.safe_read import open_regular
from axiom.rational_check import rational, wire, OPS
from axiom.validate import SCHEMA_PATH

FORMAT = "AXIOM-FINITE-POLYNOMIAL-ASSERTION/0.1"
RESULT_FORMAT = "AXIOM-FINITE-POLYNOMIAL-RESULT/0.1"
POLYNOMIAL_SCHEMA = SCHEMA_PATH.with_name("finite-polynomial-assertion-0.1.schema.json")
MAX_INPUT = 256 * 1024
MAX_ASSIGNMENTS = 2_000
MAX_DEGREE = 4
MAX_BITS = 4096


def bounded(value):
    """Reject pathological intermediate arithmetic rather than issue a verdict."""
    if abs(value.numerator).bit_length() > MAX_BITS or value.denominator.bit_length() > MAX_BITS:
        raise ValueError("polynomial intermediate exceeds exact arithmetic bit limit")
    return value


def prepare(raw):
    schema_raw = POLYNOMIAL_SCHEMA.read_bytes()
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
            raise ValueError("finite polynomial grid exceeds 2000 assignments")
        grids.append((low, step, count))
    index = {name: i for i, name in enumerate(names)}

    def compile_constraint(constraint):
        terms = []
        seen = set()
        for monomial in constraint["terms"]:
            coefficient = rational(monomial["coefficient"])
            if not coefficient:
                raise ValueError("expected nonzero reduced coefficient")
            powers = []
            for name, exponent in monomial["powers"].items():
                if name not in index or type(exponent) is not int or not 1 <= exponent <= MAX_DEGREE:
                    raise ValueError("expected declared variable with positive bounded integer exponent")
                powers.append((index[name], exponent))
            powers = tuple(sorted(powers))
            if sum(exponent for _, exponent in powers) > MAX_DEGREE or powers in seen:
                raise ValueError("duplicate monomial or excessive total degree")
            seen.add(powers)
            terms.append((powers, coefficient))
        return terms, OPS[constraint["op"]], rational(constraint["rhs"])

    assumptions = [compile_constraint(a) for a in doc["assumptions"]]
    conclusion = compile_constraint(doc["conclusion"])
    # All grid and polynomial syntax/cardinality checks precede allocation.
    domains = [tuple(low + step * i for i in range(count)) for low, step, count in grids]
    return doc["claim_id"], names, domains, domain_count, assumptions, conclusion, digest(schema_raw)


def evaluate(constraint, values):
    terms, comparison, rhs = constraint
    lhs = Fraction(0)
    for powers, coefficient in terms:
        value = coefficient
        for index, exponent in powers:
            value = bounded(value * bounded(values[index] ** exponent))
        lhs = bounded(lhs + value)
    return lhs, comparison(lhs, rhs)


def check_assertion(path, pin, expect_status=None):
    if not re.fullmatch(r"[a-f0-9]{64}", pin):
        raise ValueError("expected lowercase SHA-256 assertion pin")
    with open_regular(path) as stream:
        raw = stream.read(MAX_INPUT + 1)
    if len(raw) > MAX_INPUT:
        raise ValueError("assertion exceeds local size limit")
    if digest(raw) != pin:
        raise ValueError("assertion digest differs from independent pin")
    claim_id, names, domains, domain_count, assumptions, conclusion, schema_digest = prepare(raw)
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
        raise ValueError("actual polynomial outcome differs from independent expected status")
    return {
        "format": RESULT_FORMAT,
        "claim_id": claim_id,
        "assertion_sha256": pin,
        "schema_sha256": schema_digest,
        "backend": {"name": "AXIOM finite polynomial grid enumeration", "version": "0.1",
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
        parser.error(f"finite polynomial check failed: {exc}")
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
