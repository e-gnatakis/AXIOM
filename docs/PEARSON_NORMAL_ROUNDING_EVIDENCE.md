# Existing-profile check of two represented binary64 Pearson outcomes

This fixed demonstration uses the actual reviewed Library [EXP-019 exact Pearson synthetic contract](https://github.com/e-gnatakis/LibraryOfAlexandriAI/tree/610fca6f372bbb870e689fe2779559d18dd6a9d4/experiments/exp019-pearson-contract) (#99, tree `e0bccb6487d93dbcc8232d99246702a6b8cf4aed`). It checks only the two normal irrational cases and one deliberately adjacent-bit false control, using **existing AXIOM native finite rational and independent interval certificate verifiers**. No new profile, source decoding API, rounding algorithm, public service or universal theorem is introduced. This is exact numerical evidence for these represented inputs, **not** evidence that the historical EXP-019 traces/correlations were reproduced or that their discrepancy's cause was established; raw historical traces are absent. No physical, population, scientific or canonical claim.

## Exact source and preimplementation independent design

The exact public [frozen inputs](../examples/pearson-normal-rounding/library-frozen-cases.json) SHA `840fffbef10f02a60a661eacdf92609c6f0dbbc4a95bb64b236ce44e77ff4697` and [actual Library result](../examples/pearson-normal-rounding/library-result.json) SHA `18da0e2108130fa453b2ecbd98ce7d30f762cffcba5fd44ce0b860581acd018c` are preserved as caller-owned artifacts; no new source data, altered expected result or private input. Only the two named case entries and their **actual_bits** are selected. The [frozen proof design](../examples/pearson-normal-rounding/frozen-proof-design.json) SHA `2c63cbed84af5e5c233bb498c8f4a7a4e35d5d25112a2be4809194b3586decea` was independently calculated before running the native checkers: decode represented values using binary64 `struct` then exact Fraction, calculate centered integer variance/covariance and integer midpoint margins, and hand-author existing finite assertions and exact degree-zero Bernstein certificates. Regression independently decodes sign/exponent/fraction bits without `struct`, computes scaled centered values, derives all six assertion byte objects from the actual source and result, and checks their exact bytes. Independent certificate verifier does not call the producer.

For x=[1,2,3], y=[1,1,2] or its negation, define C=nΣxy−ΣxΣy, Vx=nΣx²−(Σx)², Vy analogously. Actual C=+3/−3, Vx=6, Vy=2, positive denominators. Native singleton rational checks verify sign of C with explicit positive variance prerequisites, and the exact equality C²−(3/4)VxVy=0 (singleton C² and VxVy independently derived from both source cases). Hence r=±√(3/4). Sign matches actual result bits `3febb67ae8584caa` and `bfebb67ae8584caa`. These are not empirical population correlation claims; no rounding operation is approximated.

Both observed magnitudes are in the same normal binade with significand M=7800463371553962, q=M/2^53. The exact rounding-bin midpoints are (2M−1)/2^54 and (2M+1)/2^54 (neighbors independently decoded by the regression). For strict interior membership, comparing r² with their squares is valid because the magnitudes are positive. Multiply by 2^108, obtaining integer margins; subtract 1 to prove **strict** positivity via existing nonnegativity checker (integer D−1≥0 iff D>0).

- Lower: 3·2^106−(2M−1)^2−1 = **59404585790058262**.
- Upper: (2M+1)^2−3·2^106−1 = **2999121182373432**.
- Deliberate adjacent-higher magnitude `3febb67ae8584cab` (M+1): lower margin **−2999121182373434**, direct refutation. This is not a recorded Library prediction or changed original result.

Encode 2M±1 using exact two base-2^27 limbs, and 2^106 using 4·(2^26)^4, keeping all AST literals ≤1e9 and normalized integer values within existing bounds. Represent each constant polynomial on the dummy closed interval [0,1] with variable `t`: degree zero, one coefficient, one full depth-zero leaf suffices for positive margin; t=0 is an exact negative witness for the deliberate false lower margin. No extrapolation or statistical assumption; strict midpoint membership implies unique nearest representable result in these exact normal cases, with no tie to adjudicate. Subnormal, signed zero, constant/undefined, ties, extreme-scale and arbitrary data/rounding behavior are outside this AXIOM association (the separate Library contract has broader synthetic tests).

## Native artifacts and replay

All statements, hand-authored certificates where needed, and actual raw native reports are stored in [examples/pearson-normal-rounding](../examples/pearson-normal-rounding/). The frozen design supplies exact assertion/certificate pins and case scope. Existing finite rational schema SHA `7af8427855059ffa150dd057cf32e2198d0b5e9b6d8dcd29dccee7504c756e73`, interval schema SHA `ede1a57b7da8d7cf8d4736fb1fabdd2a4becb7d790c49a72da8cf9a498f0a9af`, certificate schema SHA `9cf041aa918c3a7e2dffbc58e0eb5567725d9f21747ff7743905683b54848f23`.

| Assertion | Native outcome | Report SHA-256 |
|---|---|---|
| pearson-positive-sign | ACCEPTED (one applicable assignment) | `700a1f295828a5cfe06d913d882acde7f93467efc7aefaf947341a0a09cda1d7` |
| pearson-negative-sign | ACCEPTED (one applicable assignment) | `181a546e4dd8bc7077d4cbd06aca4dd32456d965f074183d08e8130e396e486a` |
| pearson-square-three-quarters | ACCEPTED (one applicable assignment) | `de54a4d85f32dfa2e9ca0083f2ba86330f1d9b2442a102ee10d2f8fda241996b` |
| pearson-normal-lower | CERTIFICATE_VALID / ACCEPTED (168 integer ops) | `839e4a7923b17b658c5d1acacb5b31a9a9781725e180860e2e309f6aff33ca3b` |
| pearson-normal-upper | CERTIFICATE_VALID / ACCEPTED (168 integer ops) | `5eaf9ea5f4c5c419aa05c8c2519e6d71773ea5d1ad37ac252600c9bb197ff5d0` |
| pearson-adjacent-higher-false-lower | CERTIFICATE_VALID / REJECTED (182 integer ops) | `960212c1dc5627ceeae2d12abb5cb011a4904af6f52a4c2f592c2d6f6977b324` |

Example installed native independent negative certificate replay using independently reviewed pins:

```sh
axiom-nonnegativity-certificate verify examples/pearson-normal-rounding/pearson-adjacent-higher-false-lower-assertion.json \
  --input-sha256 99feed43e3de97c6d3dd9893711365c32a6ba0ac9c5c251c5ab9514b20274e38 \
  --schema-sha256 ede1a57b7da8d7cf8d4736fb1fabdd2a4becb7d790c49a72da8cf9a498f0a9af \
  --certificate-schema-sha256 9cf041aa918c3a7e2dffbc58e0eb5567725d9f21747ff7743905683b54848f23 \
  --certificate examples/pearson-normal-rounding/pearson-adjacent-higher-false-lower-certificate.json \
  --certificate-sha256 6505e30d362f938a912a88a78edf4567ce7f92e5783327e043e21641e5f5f184
```

A successful `CERTIFICATE_VALID` here means independently verified refutation of the wrong lower bound, not acceptance of an adjacent-bit claim. The actual tests use the in-process native `check_assertion_bytes` and `certificate_verification_report` with external process functions and the interval certificate producer forbidden, and compare exact raw reports. Coordinated rehashes of forged positive coefficients and false negative witness are rejected. No new executable, package profile, network fetch, process-launch test or CI step. Existing ordinary tests reproduce the six checks and exact source-to-assertion binding. All provenance pointers remain independently pinned caller declarations; no authenticated identity, historical cause or scientific promotion follows.
