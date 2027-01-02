"""Exploratory paired differences of published NOAA annual means. No trend inference."""
import argparse
import csv
from fractions import Fraction
import json
from pathlib import Path

from axiom import bernstein_interval as interval, polynomial_identity as identity
from replay import SOURCE, check_source, check_sources, require, tool


def hundredths(text):
    number = Fraction(text) * 100
    require(number.denominator == 1 and number > 0, "Invalid annual value or uncertainty")
    return number.numerator


def ppm(value):
    return f"{'-' if value < 0 else ''}{abs(value) // 100}.{abs(value) % 100:02d}"


def rational(n):
    return {"num": n, "den": 1}


def const(n):
    return {"op": "const", "value": rational(n)}


def margin(year, delta, uncertainties):
    """Check D² >= 4 Var(D) along the segment from diagonal to worst case.

    t in [0,1] mixes diagonal covariance with the rank-one covariance
    aligned with the four contrast signs. Quantities use 0.01 ppm units.
    The separate positive sign check is essential before squaring.
    """
    diagonal = sum(u*u for u in uncertainties)
    worst = sum(uncertainties)**2
    intercept, slope = delta**2 - 4*diagonal, -4*(worst - diagonal)
    claim = {"format": interval.FORMAT, "claim_id": f"paired-margin-{year}", "variable": "t",
             "interval": {"lower": rational(0), "upper": rational(1)},
             "polynomial": {"op": "add", "args": [
                 const(intercept), {"op": "mul", "args": [const(slope), {"op": "var", "name": "t"}]}]}}
    result = interval.verify(json.dumps(claim, sort_keys=True).encode(), interval.INTERVAL_SCHEMA.read_bytes())
    status = result["status"]
    require(status in ("ACCEPTED", "REJECTED"), "Unresolved interval check")
    require((status == "ACCEPTED") == (abs(delta) >= 2*sum(uncertainties)),
            "AXIOM disagrees with direct bound")
    witness = result["counterexample"]
    if witness:
        point = witness["assignment"]["t"]
        t = Fraction(point["num"], point["den"])
        require(0 <= t <= 1 and intercept + slope*t < 0, "Invalid interval counterexample")
    return {"diagonal_variance_in_0.0001_ppm2": diagonal,
            "worst_two_u_ppm": ppm(2*sum(uncertainties)),
            "positive_at_least_two_u_diagonal": delta > 0 and intercept >= 0,
            "positive_at_least_two_u_all_covariances": delta > 0 and status == "ACCEPTED",
            "axiom_squared_margin": status, "counterexample": witness}


def adjacent_identity(include_covariance):
    """For uncorrelated annual errors with variances a,b,c the shared term is -b."""
    a, b, c = [{"op": "var", "name": name} for name in "abc"]
    terms = [a, b, b, c]
    if include_covariance:
        terms.append({"op": "mul", "args": [const(-2), b]})
    claim = {"format": identity.FORMAT, "claim_id": "adjacent-difference-variance",
             "variables": list("abc"), "left": {"op": "add", "args": terms},
             "right": {"op": "add", "args": [a, c]}}
    result = identity.verify(json.dumps(claim, sort_keys=True).encode(), identity.IDENTITY_SCHEMA.read_bytes())
    return {"status": result["status"], "counterexample": result["counterexample"]}


def average_increment(pairs, data):
    """Sum coefficients by year before propagating diagonal annual covariance."""
    weights = {}
    for pair in pairs:
        for year, sign in zip(pair["years"], (1, -1, -1, 1), strict=True):
            weights[year] = weights.get(year, 0) + sign
    weights = {y: c for y, c in weights.items() if c}
    require(weights == {1980: 1, 1989: -1, 2010: -1, 2019: 1}, "Unexpected endpoint weights")
    scale = 100 * len(pairs)
    mean = Fraction(sum(c*data[y][0] for y, c in weights.items()), scale)
    require(mean == sum(Fraction(p["difference_ppm"]) for p in pairs)/len(pairs), "Telescoping mismatch")
    correct = sum((c*data[y][1])**2 for y, c in weights.items())
    naive = sum(p["diagonal_variance_in_0.0001_ppm2"] for p in pairs)
    shared = sum(data[y][1]**2 for y in data if 1980 < y < 1989 or 2010 < y < 2019)
    require(naive - 2*shared == correct, "Adjacent covariance mismatch")
    return {"mean_difference_ppm": str(mean),
            "annual_errors_uncorrelated_variance_ppm2": str(Fraction(correct, scale**2)),
            "incorrect_independent_pairs_variance_ppm2": str(Fraction(naive, scale**2)),
            "variance_inflation_ratio": str(Fraction(naive, correct)),
            "axiom_adjacent_with_covariance": adjacent_identity(True),
            "axiom_adjacent_omitting_covariance": adjacent_identity(False)}


def compare(raw):
    check_source(raw)
    rows = csv.DictReader(line for line in raw.decode().splitlines() if not line.startswith("#"))
    data = {}
    for row in rows:
        year = int(row["year"])
        require(year not in data, "Duplicate year")
        data[year] = (hundredths(row["mean"]), hundredths(row["unc"]))
    pairs = []
    for y in range(1981, 1990):
        years = [y-1, y, y+29, y+30]
        require(all(k in data for k in years), "Missing year")
        a, b, c, d = [data[k][0] for k in years]
        u = [data[k][1] for k in years]
        early, late = b-a, d-c
        delta = late - early
        exact = tool("rational.calculate", op="subtract", left=rational(late), right=rational(early))
        require(exact == rational(delta), "KOINON contrast mismatch")
        pairs.append({"years": years, "early_increment_ppm": ppm(early), "late_increment_ppm": ppm(late),
                      "difference_ppm": ppm(delta), "unc_ppm": list(map(ppm, u)),
                      "positive": delta > 0, "positive_after_rounding_envelope": delta > 2,
                      **margin(y, delta, u)})
    keys = ("positive", "positive_after_rounding_envelope", "positive_at_least_two_u_diagonal",
            "positive_at_least_two_u_all_covariances")
    return {"annual_csv_sha256": SOURCE, "pairs": pairs, "counts": {k: sum(row[k] for row in pairs) for k in keys},
            "average_increment": average_increment(pairs, data),
            "all_later_increments_larger": all(row["positive"] for row in pairs),
            "scope": "Exploratory annual-mean differences. Conditional sensitivity using printed unc as "
                     "marginal standard uncertainty. Separate rounding scenario. No probability, NOAA "
                     "growth-rate product, independent replication or long-term acceleration estimate."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library", type=Path)
    path = parser.parse_args().library / "data/noaa-co2/co2_annmean_gl.csv"
    check_sources()
    print(json.dumps(compare(path.read_bytes()), indent=2, sort_keys=True))
