"""Reproduce one NIST Longley R-squared decimal, using only a pinned local file.

Research candidate, not an installed AXIOM backend or a generic data parser.
No download, external program, dependency, or source-data redistribution.
"""
import argparse
from fractions import Fraction
from hashlib import sha256
import json
from math import prod
from pathlib import Path
import sys

SOURCE_SHA256 = "fc4b0c824f8f0b834eb8e7d1c4c7e0b3cebdd7987bcb085e8f5e1007582480ea"
SOURCE_BYTES = 2987


def require(condition, message):
    if not condition:
        raise ValueError(message)


def dot(a, b):
    return sum((i * j for i, j in zip(a, b, strict=True)), Fraction(0))


def replay(path):
    require(path.is_file(), "expected a local regular file")
    with path.open("rb") as source:
        raw = source.read(SOURCE_BYTES + 1)
    require(len(raw) == SOURCE_BYTES and sha256(raw).hexdigest() == SOURCE_SHA256,
            "source length or SHA-256 mismatch")
    lines = raw.decode("ascii").splitlines()
    require(len(lines) == 76 and lines[59].split() ==
            ["Data:", "y", "x1", "x2", "x3", "x4", "x5", "x6"], "source layout mismatch")
    rows = [tuple(map(Fraction, line.split())) for line in lines[60:]]
    require(len(rows) == 16 and all(len(row) == 7 for row in rows), "data layout mismatch")
    x = [[Fraction(1), *row[1:]] for row in rows]
    y = [row[0] for row in rows]
    n, p = len(x), len(x[0])
    cols = list(zip(*x))

    # Exact normal-equation solve; nonzero Gram determinant proves full rank.
    a = [[dot(i, j) for j in cols] + [dot(i, y)] for i in cols]
    det_g = Fraction(1)
    for i in range(p):
        z = next((j for j in range(i, p) if a[j][i]), None)
        require(z is not None, "rank-deficient normal matrix")
        if i != z:
            a[z], a[i] = a[i], a[z]
            det_g = -det_g
        pivot = a[i][i]
        det_g *= pivot
        a[i] = [v / pivot for v in a[i]]
        for j in range(p):
            if j != i:
                mul = a[j][i]
                a[j] = [v - mul * w for v, w in zip(a[j], a[i], strict=True)]
    require(det_g > 0, "nonpositive Gram determinant")
    beta = [r[-1] for r in a]
    residual = [b - dot(r, beta) for r, b in zip(x, y, strict=True)]
    require(all(dot(c, residual) == 0 for c in cols), "normal residual not orthogonal")
    sse = dot(residual, residual)
    mean = sum(y, Fraction(0)) / n
    centered = [b - mean for b in y]
    sst = dot(centered, centered)
    require(sst > 0, "zero total sum of squares")
    r_squared = 1 - sse / sst

    # Different exact computation; Gram-Schmidt on original columns,
    # orthogonal projection of y with no normal-equation solve.
    orthogonal = []
    for col in cols:
        u = list(col)
        for v in orthogonal:
            weight = dot(u, v) / dot(v, v)
            u = [a - weight * b for a, b in zip(u, v, strict=True)]
        require(dot(u, u) > 0 and all(dot(u, v) == 0 for v in orthogonal),
                "invalid orthogonal projection basis")
        orthogonal.append(u)
    sse_other = dot(y, y) - sum((dot(y, u)**2 / dot(u, u) for u in orthogonal), Fraction(0))
    require(sse_other == sse and prod(dot(u, u) for u in orthogonal) == det_g,
            "exact methods disagree")

    controls = []
    for claim, expected in (("0.995479004577296", True), ("0.995479004577297", False)):
        c = Fraction(claim)
        half = Fraction(1, 2 * 10**15)
        left = r_squared - (c - half)
        right = (c + half) - r_squared
        accepted = left > 0 and right > 0
        # The known adjacent-higher control must be strictly outside. A tie
        # would be inconclusive rather than a checked rounding refutation.
        require((accepted and expected) or (not expected and (left < 0 or right < 0)),
                "unexpected or tied rounding result")
        controls.append({"claim": claim, "strict_interval_accepted": accepted,
                         "left_margin": str(left), "right_margin": str(right)})
    return {"source_sha256": SOURCE_SHA256, "source_bytes": SOURCE_BYTES,
            "observations": n, "design_rank": p, "gram_determinant": str(det_g),
            "sse": str(sse), "sst": str(sst), "r_squared": str(r_squared),
            "exact_methods_agree": True, "controls": controls,
            "native_axiom_profile_executed": False, "scientific_truth_established": False,
            "canonical_promotion_authorized": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    try:
        result = replay(args.source)
    except (OSError, ValueError) as error:
        print("Longley replay refused:", error, file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
