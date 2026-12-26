"""Deterministic source-conditioned ATG unit-distance bridge replay.

This is an original local calculation and metadata attachment, not a byte
capture or verification of either external paper. Native AXIOM checks only
the formal residual identity in the declared polynomial ring.
"""
import argparse
from copy import deepcopy
from fractions import Fraction as F
from itertools import combinations, product
import json
from pathlib import Path
import sys

from axiom.exact import digest, encoded
from axiom.polynomial_identity import verify, IDENTITY_SCHEMA
from axiom.identity_certificate import (
    certificate_verification_report, CERT_SCHEMA, FORMAT,
)

SOURCE_PIN = "9ee5626546ab41cb9c4fe29adf45e743b7444b34311291d78fbeb0f4405fa6e9"
SCHEMA_PIN = "90570c13b8f23206efb35671e95f3d021575b8513a6598793356777fa5a3beb2"
CERT_SCHEMA_PIN = "a32cf479c230963f7e0ec8d3c9d5f280ba2aebe33538b7cbf49e4699bdffa4cb"
CLAIM_ID = "atg-unit-distance-bridge-01"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load_metadata(raw, source_pin):
    require(source_pin == SOURCE_PIN and digest(raw) == SOURCE_PIN,
            "source metadata differs from independently frozen version")
    meta = json.loads(raw)
    require(meta["claim_id"] == CLAIM_ID and
            meta["source_binary_pin_status"] == "NOT_AVAILABLE" and
            all(s["source_binary_sha256"] is None for s in meta["sources"]),
            "source metadata scope differs")
    return meta


def con(n):
    return {"op": "const", "value": {"num": n, "den": 1}}


def var(name):
    return {"op": "var", "name": name}


def power(node, n):
    return {"op": "pow", "base": node, "exponent": n}


def add(*args):
    return {"op": "add", "args": list(args)}


def mul(*args):
    return {"op": "mul", "args": list(args)}


def identity_cases(meta):
    a, b, r = (var(name) for name in meta["formal_identity"]["variables"])
    def lhs(mixed):
        return add(power(add(mul(con(2), a), mul(b, r)), 2),
                   power(mul(b, r), 2),
                   mul(con(-4), add(power(a, 2), power(b, 2),
                                    mul(con(mixed), a, b, r))))
    residual = mul(con(2), power(b, 2), add(power(r, 2), con(-2)))
    for name, left, right, status in (
        ("formal-residual-identity", lhs(1), residual, "ACCEPTED"),
        ("wrong-mixed-coefficient", lhs(2), residual, "REJECTED"),
        ("drop-residual", lhs(1), con(0), "REJECTED"),
    ):
        yield name, {"format": "AXIOM-POLYNOMIAL-IDENTITY/0.1",
                     "claim_id": CLAIM_ID+":"+name, "variables": ["a", "b", "r"],
                     "left": left, "right": right}, status


def native_check(name, doc, expected, schema, cert_schema):
    raw = encoded(doc)+b"\n"
    ap = digest(raw)
    result = verify(raw, schema)
    require(result["status"] == expected, "native polynomial outcome differs")
    certificate = {k: result[k] for k in ("claim_id", "variables", "status",
                                           "left_terms", "right_terms", "difference_terms",
                                           "counterexample")}
    certificate.update(format=FORMAT, assertion_sha256=ap, assertion_schema_sha256=SCHEMA_PIN,
                       certificate_schema_sha256=CERT_SCHEMA_PIN)
    cert_raw = encoded(certificate)+b"\n"
    cert_pin = digest(cert_raw)
    checked = certificate_verification_report(raw, schema, cert_raw, cert_schema, ap,
                                               SCHEMA_PIN, CERT_SCHEMA_PIN, cert_pin)
    require(checked["status"] == "CERTIFICATE_VALID" and checked["verified_outcome"] == expected,
            "independent certificate replay differs")
    require(not any(checked[k] for k in ("canonical_promotion_authorized",
                                        "scientific_truth_established", "producer_authenticated")),
            "native scope flags differ")
    corrupt = deepcopy(certificate)
    corrupt["left_terms"][0]["coefficient"]["num"] += 5
    badraw = encoded(corrupt)+b"\n"
    try:
        certificate_verification_report(raw, schema, badraw, cert_schema, ap, SCHEMA_PIN,
                                        CERT_SCHEMA_PIN, digest(badraw))
    except ValueError as ex:
        require(str(ex) == "certificate coefficient map differs from independent expansion",
                "tamper refused for unexpected reason")
    else:
        raise ValueError("repinned coefficient mutation accepted")
    return {"case": name, "native_status": expected, "assertion_sha256": ap,
            "certificate_sha256": cert_pin, "producer_sha256": digest(encoded(result)+b"\n"),
            "verification_sha256": digest(encoded(checked)+b"\n"),
            "producer_ops": result["arithmetic_operations"],
            "independent_ops": checked["independent_integer_operations"],
            "counterexample": result["counterexample"], "repinned_tamper_refused": True,
            "scope_flags_false": True}


def coefficients(da, db):
    """Independent Z[r]/(r^2-2) square of both doubled coordinates."""
    def square(x, y):
        return x*x+2*y*y, 2*x*y
    x, y = square(2*da, db), square(0, db)
    numerator = x[0]+y[0], x[1]+y[1]
    require(all(v % 4 == 0 for v in numerator), "nonintegral grid coefficient")
    actual = tuple(v//4 for v in numerator)
    require(actual == (da*da+db*db, da*db), "finite coefficient map differs")
    return actual


def cut_rank(edges, n, vertices):
    """Actual 0/1 support rows, equal or disjoint proof of exact rank over Q/C."""
    left = set(vertices)
    incident = [[k for k, edge in enumerate(edges) if i in edge] for i in range(n)]
    rows = {}
    for assignment in range(1 << len(edges)):
        local = [sum(((assignment >> k) & 1) << j for j, k in enumerate(inc))
                 for inc in incident]
        row = tuple(local[i] for i in range(n) if i in left)
        col = tuple(local[i] for i in range(n) if i not in left)
        rows.setdefault(row, set()).add(col)
    supports = {frozenset(v) for v in rows.values()}
    distinct = set()
    for support in supports:
        require(not distinct.intersection(support), "nonidentical row supports overlap")
        distinct.update(support)
    rank = len(supports)
    cross = sum((x in left) != (y in left) for x, y in edges)
    require(rank == 2**cross, "exact flattening rank differs from crossing count")
    return {"vertices": vertices, "crossing_edges": cross, "rank": rank,
            "nonzero_entries": 1 << len(edges), "equal_or_disjoint_rows": True}


def finite_case(meta):
    grid = meta["frozen_grid"]
    points = list(product(grid["a_values"], grid["b_values"]))
    rows, plus, minus = [], [], []
    for i, j in combinations(range(len(points)), 2):
        da, db = (points[i][k]-points[j][k] for k in range(2))
        A, B = coefficients(da, db)
        # Separate classical premise: because either real root r of r^2=2
        # is irrational, A+B*r=1 iff integer A=1 and B=0.
        unit_plus = A == 1 and B == 0
        unit_minus = A == 1 and -B == 0
        if unit_plus:
            plus.append([i, j])
        if unit_minus:
            minus.append([i, j])
        rows.append({"pair": [i, j], "A": A, "B_plus": B, "B_minus": -B,
                     "unit_plus": unit_plus, "unit_minus": unit_minus})
    require(plus == minus, "conjugate edge sets differ")
    degrees = [sum(i in e for e in plus) for i in range(len(points))]
    dims = [2**d for d in degrees]
    expected = grid["positive_expected"]
    ranks = [cut_rank(plus, len(points), c["vertices"]) for c in expected["cut_ranks"]]
    require(len(points) == expected["points"] and len(rows) == expected["unordered_pairs"] and
            len(plus) == expected["unit_edges_each_embedding"] and
            degrees == expected["degree_sequence"] and dims == expected["local_dimensions"] and
            len(plus) == expected["edge_wire_cost"] and
            all(r["rank"] == c["rank"] for r, c in zip(ranks, expected["cut_ranks"])),
            "frozen finite expected result differs")
    require(sum(degrees) == 2*len(plus), "degree sum differs from edge count")
    controls = meta["finite_controls"]
    require(len(plus) != controls["wrong_edge_count"] and
            max(dims) > controls["insufficient_maximum_local_dimension"],
            "false finite claim unexpectedly holds")
    coarse = meta["coarse_control"]
    da, db = coarse["da"], coarse["db"]
    lo, hi = map(F, coarse["r_interval"])
    # Do NOT use the reduced A+B*r expression after relaxing r^2=2.
    # The original norm for real r is its unreduced convex quadratic.
    c0, c1, c2 = F(da*da), F(da*db), F(db*db, 2)
    require(c2 > 0, "coarse quadratic must be strictly convex")
    center = -c1/(2*c2)
    require(lo <= center <= hi, "coarse vertex lies outside interval")
    def original_norm(r):
        direct = (da+db*r/2)**2+(db*r/2)**2
        require(direct == c0+c1*r+c2*r*r, "unreduced norm mismatch")
        return direct
    minimum = original_norm(center)
    ends = [(r, original_norm(r)) for r in (lo, hi)]
    maximizing_r, maximum = max(ends, key=lambda x: x[1])
    def wire(value):
        return {"num": value.numerator, "den": value.denominator}
    bounds = {"lower": wire(minimum), "upper": wire(maximum)}
    require(bounds == coarse["expected_squared_distance_interval"] and
            minimum < 1 < maximum and lo <= 0 <= hi and original_norm(F(0)) == 1,
            "coarse interval does not overlap unit value")
    return {"points": [list(x) for x in points], "pairs": rows, "unit_edges_plus": plus,
            "unit_edges_minus": minus, "unit_edge_count": len(plus), "degree_sequence": degrees,
            "local_dimensions": dims, "maximum_local_dimension": max(dims),
            "edge_wire_cost_conditional": len(plus), "degree_sum": sum(degrees),
            "exact_cut_ranks": ranks, "negative_edge_count_refuted": True,
            "negative_dim_cap_refuted": True,
            "coarse_squared_distance_interval": bounds,
            "coarse_minimizing_r": wire(center), "coarse_maximizing_r": wire(maximizing_r),
            "coarse_unit_witness_r": wire(F(0)),
            "coarse_unit_classification": "INCONCLUSIVE"}


def replay(raw, source_pin):
    meta = load_metadata(raw, source_pin)
    schema, cs = IDENTITY_SCHEMA.read_bytes(), CERT_SCHEMA.read_bytes()
    require(digest(schema) == SCHEMA_PIN and digest(cs) == CERT_SCHEMA_PIN,
            "native schema pins differ")
    native = [native_check(*case, schema, cs) for case in identity_cases(meta)]
    finite = finite_case(meta)
    return {"format": "AXIOM-ATG-UNIT-DISTANCE-REPLAY/0.1", "claim_id": CLAIM_ID,
            "source_metadata_sha256": SOURCE_PIN, "source_binary_sha256": None,
            "source_binary_rechecked": False, "source_identity_authenticated": False,
            "native_assertion_schema_sha256": SCHEMA_PIN,
            "native_certificate_schema_sha256": CERT_SCHEMA_PIN, "native_cases": native,
            "native_scope": "formal polynomial residual identity only",
            "root_relation_and_irrationality_separate_classical_argument": True,
            "finite_graph_and_cut_checks_native_verified": False,
            "finite_exact": finite, "full_atg_theorem_verified": False,
            "unit_distance_theorem_verified": False, "physics_derived": False,
            "scientific_truth_established": False, "producer_authenticated": False,
            "canonical_promotion_authorized": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-metadata", type=Path, required=True)
    parser.add_argument("--source-metadata-sha256", required=True)
    args = parser.parse_args()
    try:
        result = replay(args.source_metadata.read_bytes(), args.source_metadata_sha256)
    except (OSError, ValueError, TypeError, KeyError) as ex:
        parser.error(str(ex))
    sys.stdout.buffer.write(encoded(result)+b"\n")


if __name__ == "__main__":
    main()
