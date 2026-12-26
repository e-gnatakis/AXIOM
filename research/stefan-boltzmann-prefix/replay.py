"""Deterministic, source-conditioned Stefan–Boltzmann prefix exercise.

The source metadata is a fixed reviewed factual transcription, not a byte
capture of an external publication. Native AXIOM checks only the bounded
polynomial consequences of independently stated mathematical premises.
"""
import argparse
from copy import deepcopy
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from axiom.exact import encoded, digest
from axiom.bernstein_interval import verify, INTERVAL_SCHEMA
from axiom.bernstein_certificate import (
    certificate_verification_report, CERT_SCHEMA, FORMAT,
)

SOURCE_PIN = "e60de5e06435c58a71d1081cb77985754eeac908caf47b6722b5f0db1bfd2ee0"
SCHEMA_PIN = "ede1a57b7da8d7cf8d4736fb1fabdd2a4becb7d790c49a72da8cf9a498f0a9af"
CERT_SCHEMA_PIN = "9cf041aa918c3a7e2dffbc58e0eb5567725d9f21747ff7743905683b54848f23"
CLAIM_ID = "stefan-boltzmann-codata2022-prefix-01"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def wire(x):
    f = F(x)
    return {"num": f.numerator, "den": f.denominator}


def from_wire(x):
    return F(x["num"], x["den"])


def load_frozen_metadata(raw, source_pin):
    """Fail closed before any native backend or publication access."""
    require(source_pin == SOURCE_PIN and digest(raw) == SOURCE_PIN,
            "source metadata differs from independently frozen version")
    meta = json.loads(raw)
    require(meta["claim_id"] == CLAIM_ID and
            meta["source_binary_pin_status"] == "NOT_AVAILABLE" and
            all(x["source_binary_sha256"] is None for x in meta["sources"]),
            "source mapping or source-binary scope differs")
    return meta


def arithmetic(meta):
    """Check exact arithmetic consequences of explicitly stated premises."""
    series = meta["frozen_series"]
    n, m = series["atan_1_over_5_even_terms"], series["atan_1_over_239_even_terms"]
    require((n, m) == (12, 4), "frozen series counts differ")

    def truncation(count, q):
        return sum((F((-1)**i, (2*i+1)*q**(2*i+1)) for i in range(count)), F(0))

    # From alternating arctan series, even truncation < atan < next odd.
    lo = 16*truncation(n, 5) - 4*truncation(m+1, 239)
    hi = 16*truncation(n+1, 5) - 4*truncation(m, 239)
    L = from_wire(series["rational_pi_lower"])
    U = from_wire(series["rational_pi_upper"])
    require(L <= lo < hi <= U and L > 0, "pi enclosure failed")
    z, b = F(1, 5), F(1, 239)
    t2 = 2*z/(1-z*z)
    t4 = 2*t2/(1-t2*t2)
    require((t4-b)/(1+t4*b) == 1, "Machin tangent arithmetic failed")
    # 0 < 4 atan(1/5) - atan(1/239) < 4/5 < pi/2 (from 3<pi).
    require(4*(z-z**3/3)-b > 0 and 4*z < F(3, 2),
            "Machin principal-branch inequalities failed")

    constants = meta["constants"]
    def value(name):
        v = constants[name]
        return F(v["num"], 10**v["den_power10"])

    claims = meta["claims"]
    C = F(2, 15)*value("k")**4*10**claims["scaled_power10"]/value("h")**3/value("c")**2
    eps = from_wire(claims["positive_margin_scaled"])
    lower, upper = claims["positive"]["lower"], claims["positive"]["upper"]
    adjacent = claims["adjacent_negative"]["lower"]
    require(claims["positive"]["strict"] and claims["adjacent_negative"]["strict"] and
            adjacent == upper and claims["adjacent_negative"]["upper"] > adjacent,
            "claim interval mapping differs")
    lo_sigma, hi_sigma = C*L**5, C*U**5
    require(C > 0 and lower+eps < lo_sigma <= hi_sigma < upper-eps and eps > 0,
            "strict margin not established")
    coarse_lo, coarse_hi = claims["coarse"]["lower"], claims["coarse"]["upper"]
    require(C*coarse_lo**5 < lower < upper < C*coarse_hi**5,
            "coarse overlap not independently established")

    return (L, U, C, eps, {
        "pi_analytic_lower": wire(lo), "pi_analytic_upper": wire(hi),
        "pi_rational_lower": wire(L), "pi_rational_upper": wire(U),
        "tan_twice": wire(t2), "tan_four_times": wire(t4),
        "principal_branch_conditions_checked": True,
        "scaled_coefficient": wire(C),
        "scaled_sigma_lower": wire(lo_sigma), "scaled_sigma_upper": wire(hi_sigma),
        "strict_lower_margin_scaled": wire(lo_sigma-lower),
        "strict_upper_margin_scaled": wire(upper-hi_sigma),
        "epsilon_scaled": wire(eps),
        "coarse_scaled_lower": wire(C*coarse_lo**5),
        "coarse_scaled_upper": wire(C*coarse_hi**5),
        "coarse_overlap": True,
    })


def con(x):
    return {"op": "const", "value": wire(x)}


def pow_(x, n):
    return {"op": "pow", "base": x, "exponent": n}


def mul(*args):
    return {"op": "mul", "args": list(args)}


def add(*args):
    return {"op": "add", "args": list(args)}


def cases(meta, L, U, C, eps):
    """Map the source facts to a factored AST within existing profile limits."""
    c = meta["constants"]
    k, h, light = c["k"]["num"], c["h"]["num"], c["c"]["num"]
    exp = 3*c["h"]["den_power10"] - 4*c["k"]["den_power10"] + (
        2*c["c"]["den_power10"] + meta["claims"]["scaled_power10"])
    require(exp == 27 and C == F(2, 15)*F(k)**4*10**exp/F(h)**3/F(light)**2,
            "source coefficient factorization differs")
    scale = mul(con(F(2, 15)), pow_(con(k), 4), pow_(con(10**9), 3),
                pow_(con(F(1, h)), 3), pow_(con(F(1, light)), 2))
    S = mul(scale, pow_({"op": "var", "name": "x"}, 5))
    billion = con(10**9)

    def lower(n):
        q, r = divmod(n, 10**9)
        return add(S, mul(con(-q), billion), con(-r), con(-eps))

    def upper(n):
        q, r = divmod(n, 10**9)
        return add(mul(con(-1), S), mul(con(q), billion), con(r), con(-eps))

    claims = meta["claims"]
    a, b = claims["positive"]["lower"], claims["positive"]["upper"]
    n = claims["adjacent_negative"]["lower"]
    coarse = (F(claims["coarse"]["lower"]), F(claims["coarse"]["upper"]))
    for name, interval, polynomial, expected in (
        ("tight-lower", (L, U), lower(a), "ACCEPTED"),
        ("tight-upper", (L, U), upper(b), "ACCEPTED"),
        ("adjacent-lower", (L, U), lower(n), "REJECTED"),
        ("coarse-lower", coarse, lower(a), "REJECTED"),
        ("coarse-upper", coarse, upper(b), "REJECTED"),
    ):
        yield name, {"format": "AXIOM-POLYNOMIAL-NONNEGATIVITY/0.1",
                     "claim_id": CLAIM_ID+":"+name, "variable": "x",
                     "interval": {"lower": wire(interval[0]), "upper": wire(interval[1])},
                     "polynomial": polynomial}, expected


def native_check(name, document, expect, sc, cs):
    raw = encoded(document)+b"\n"
    ap = digest(raw)
    result = verify(raw, sc)
    require(result["status"] == expect, "unexpected scoped native status")
    report_raw = encoded(result)+b"\n"
    cert = {k: result[k] for k in ("claim_id", "variable", "interval", "status",
                                   "root_bernstein_coefficients", "counterexample")}
    cert["leaves"] = None if result["leaves"] is None else [
        {k:v for k,v in leaf.items() if k != "status"} for leaf in result["leaves"]]
    cert.update(format=FORMAT, assertion_sha256=ap, assertion_schema_sha256=SCHEMA_PIN,
                certificate_schema_sha256=CERT_SCHEMA_PIN)
    cert_raw = encoded(cert)+b"\n"
    cert_pin = digest(cert_raw)
    checked = certificate_verification_report(raw, sc, cert_raw, cs, ap, SCHEMA_PIN,
                                              CERT_SCHEMA_PIN, cert_pin)
    require(checked["status"] == "CERTIFICATE_VALID" and checked["verified_outcome"] == expect,
            "independent certificate replay differs")
    require(not any(checked[k] for k in ("canonical_promotion_authorized",
                                        "scientific_truth_established", "producer_authenticated")),
            "unexpected native scope flag")
    corrupt = deepcopy(cert)
    corrupt["root_bernstein_coefficients"][0] = wire(0)
    badraw = encoded(corrupt)+b"\n"
    try:
        certificate_verification_report(raw, sc, badraw, cs, ap, SCHEMA_PIN,
                                        CERT_SCHEMA_PIN, digest(badraw))
    except ValueError as ex:
        require(str(ex) == "certificate Bernstein coefficient mismatch",
                "tamper refused for unexpected reason")
    else:
        raise ValueError("repinned coefficient mutation accepted")
    return {
        "case": name, "native_status": expect,
        "assertion_sha256": ap, "producer_sha256": digest(report_raw),
        "certificate_sha256": cert_pin, "verification_sha256": digest(encoded(checked)+b"\n"),
        "producer_ops": result["arithmetic_operations"],
        "independent_ops": checked["independent_integer_operations"],
        "leaves": len(result["leaves"] or []), "repinned_tamper_refused": True,
        "scope_flags_false": True,
    }


def replay(raw, source_pin):
    meta = load_frozen_metadata(raw, source_pin)
    L, U, C, eps, computed = arithmetic(meta)
    sc, cs = INTERVAL_SCHEMA.read_bytes(), CERT_SCHEMA.read_bytes()
    require(digest(sc) == SCHEMA_PIN and digest(cs) == CERT_SCHEMA_PIN,
            "native schema pins differ")
    results = [native_check(name, doc, expected, sc, cs)
               for name, doc, expected in cases(meta, L, U, C, eps)]
    return {
        "format": "AXIOM-STEFAN-BOLTZMANN-PREFIX-REPLAY/0.1",
        "claim_id": CLAIM_ID,
        "source_metadata_sha256": SOURCE_PIN,
        "source_binary_sha256": None,
        "source_identity_authenticated": False,
        "source_binary_rechecked": False,
        "source_formula_and_analytic_premises_assumed": True,
        "analytic_and_source_mapping_native_verified": False,
        "native_assertion_schema_sha256": SCHEMA_PIN,
        "native_certificate_schema_sha256": CERT_SCHEMA_PIN,
        "exact_arithmetic": computed,
        "native_cases": results,
        "physical_mapping_decisions_conditional": [
            {"case": "positive-prefix", "status": "ACCEPTED",
             "reason": "Both strict margins hold throughout the tight pi enclosure given the source formula and stated premises."},
            {"case": "adjacent-prefix", "status": "REJECTED",
             "reason": "The proven upper bound for every x in the tight enclosure is strictly below the adjacent interval's lower endpoint."},
            {"case": "positive-prefix-coarse-pi-premise", "status": "INCONCLUSIVE",
             "reason": "The coarse interval includes both outside and inside the proposed band; native failures of universal bounds are not refutation at actual pi."},
        ],
        "scientific_truth_established": False,
        "physical_law_derived": False,
        "producer_authenticated": False,
        "canonical_promotion_authorized": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-metadata", type=Path, required=True)
    parser.add_argument("--source-metadata-sha256", required=True)
    args = parser.parse_args()
    try:
        raw = args.source_metadata.read_bytes()
        result = replay(raw, args.source_metadata_sha256)
    except (OSError, ValueError, TypeError, KeyError) as ex:
        parser.error(str(ex))
    sys.stdout.buffer.write(encoded(result)+b"\n")


if __name__ == "__main__":
    main()
