# Quantitative planar distortion of the five-point N0 illustration

This is a finite follow-up to [AXIOM #94](https://github.com/e-gnatakis/AXIOM/pull/94), not a new verification of the Alpöge RH/GRH result or an extension of ATG. The input is the exact [merged N0 report](https://github.com/e-gnatakis/AXIOM/blob/96af1ba9774158ae03ee2ee2cfad27008aa82675/research/atg-alpoge-n0-bridge/report.json), SHA-256 `4950e201dd7ba93a5f64ce119da602c6af7d998ee5d6536d909a1318c8670983`, Git blob `72cb8c00420067bf89c242e4e357775913fe9cfc`. This pins the prior exact replay artifact, not external authorship. Its source provenance and mathematical scope are described in [the prior README](../atg-alpoge-n0-bridge/README.md).

Let D be the five-by-five squared-distance matrix from that report, with the point order unchanged. For labelled planar points q_0,...,q_4 define

    delta = max_{0<=i<j<=4} | ||q_i-q_j||^2 - D_ij |.

This is additive error on squared distances, in the original scale; it is not relative distortion, ordinary distance error or a graph-preservation metric. We prove that the minimum over all such planar placements satisfies

    1/6 < min delta <= 791/2500.

No claim of optimality of the bounds is made.

## Lower bound

Let C=I-J/5 be the centering projection (J is all ones), B=-CDC/2 the centered original Gram matrix, and B'=-CD'C/2 the centered planar Gram matrix, where D' is the squared-distance matrix of an arbitrary planar placement. The original matrix B is positive definite on the four-dimensional sum-zero space H because the original configuration's anchored Gram matrix G=G2/2 has rank four and is positive definite (as in #94). On H write x=(-sum(y),y) for y in R^4. Polarization yields x^T B x=y^T G2 y/2, and ||x||^2=y^T(I+J_4)y.

For lambda=254/1000, multiply x^T(B-lambda I)x by 500 to obtain the form M1=250G2-127(I+J_4). For lambda=157/1000, multiply by 1000 to obtain M2=500G2-157(I+J_4). Both are explicit integer matrices. Their leading principal minors are:

| Matrix | 1 | 2 | 3 | 4 |
|---|---:|---:|---:|---:|
| M1 | 1246 | 10509387 | -28025032 | -110328795 |
| M2 | 2686 | 45700947 | 5666917428 | 69937132005 |

Since no leading minor vanishes, symmetric elimination gives an LDL^T congruence with successive pivots Delta_k/Delta_(k-1), where Delta_0=1. M1 has three positive pivots and one negative, M2 four positive. By congruence inertia, the restriction of B to H has three eigenvalues strictly above 254/1000 and all four strictly above 157/1000.

The planar B' has rank at most two and is centered, so choose a two-dimensional subspace U of H in its kernel. This U intersects the three-dimensional positive spectral space for B-254I/1000 in at least one dimension. Choose a unit vector in the intersection and an orthogonal unit vector in U. Then trace_U B > 411/1000. Let P be the orthogonal projector onto U. It has trace 2, Frobenius norm squared 2, and PC=CP=P. Its five diagonal entries obey sum P_ii^2 >= 4/5 by Cauchy–Schwarz. Therefore sum over off-diagonal entries P_ij^2 <= 6/5.

Now E=D'-D has zero diagonal, with each of its 20 off-diagonal entries bounded in absolute value by delta. Since B'-B=-CEC/2 and P B'=0,

    411/1000 < tr(PB) = tr(PE)/2 <= sqrt(6)*delta.

The final inequality is Cauchy–Schwarz on the off-diagonal entries. The exact integer comparison 6*411^2=1013526>1000000 shows delta>1/6 for every planar placement. To make the strict bound hold for the infimum, note that the upper witness below gives a nonempty sublevel delta<=791/2500. Translate q_0 to zero; then each remaining squared norm is bounded by D_0i+791/2500. The sublevel is closed and bounded in finite dimension, so the continuous objective attains a minimum there, which is also its global minimum. Hence the strict bound applies to the minimum.

## Explicit upper control

Use planar points (0,0), (-123,111), (221,365), (33,161), (422,-8), each divided by 100. Direct integer arithmetic gives the squared-distance matrix and residuals in [report.json](report.json) with common denominator 10000. Their maximum absolute residual numerator is 3164, yielding delta=791/2500. This witness is not optimality-certified; it does not meet the tighter proposed upper 31/100.

## Scope of replay

Native AXIOM synthesis and separate verification certify exactly the rank and signed full-rank minor determinants of eight explicit square rational matrices. A false rank-three assertion for M1 is rejected with actual rank four. Each native case rejects corrupted factor evidence as inconclusive, and missing evidence remains inconclusive. The separate exact replay checks the source pin, polarization, minor signs, scalar comparison and upper witness. The sign-to-inertia, spectral subspace, projector trace, and compactness arguments above are mathematics, not native AXIOM proof outputs. Nothing is promoted to canonical scientific verification, no novelty or physical claim is made, and no new external source material is archived.

The current archived report was generated by actually running the native code at clean source commit `96af1ba9774158ae03ee2ee2cfad27008aa82675` in memory without writing the checkout. Independent file-based replay and CI remain required before merge.

```sh
PYTHONPATH=src python -B research/atg-n0-planar-distortion/replay.py \
  --source-report research/atg-alpoge-n0-bridge/report.json \
  --schemas src/axiom/schemas | cmp - research/atg-n0-planar-distortion/report.json
PYTHONPATH=src python -B -m unittest discover -s tests -p test_atg_n0_planar_distortion.py -v
```

New authored material is outside the [limited license grant](../../LICENSE-SCOPE.md); no additional license grant is made.
