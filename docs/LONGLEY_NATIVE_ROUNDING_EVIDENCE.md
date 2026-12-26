# Existing native certificate checks of the Longley R-squared decimal

This fixed case extends the [standalone Longley research replay](RESEARCH_BASIS_2026-12-26.md)
(#80, merged source `6bab8a86209f77a65c2bfa5748bfdebdbeb9f878`) with
**three actual existing AXIOM native interval certificate checks**. They verify
exact arithmetic and decimal rounding **from the previously reproduced SSE and
SST**. They do not repeat the underlying regression solve inside a native
AXIOM profile or authenticate or verify the entire scientific paper.

## Source and explicit native scope limit

The immutable [standalone research report](../research/longley-replay/report.json)
has SHA-256 `cf8f06e852e0f934b9901b65b0c6fc4315edeb0e483a932906e15de383b2320a`.
The original [NIST ASCII source](https://itl.nist.gov/div898/strd/lls/data/LINKS/DATA/Longley.dat)
was actually retrieved and independently replayed as documented in #80 (source
SHA-256 `fc4b0c824f8f0b834eb8e7d1c4c7e0b3cebdd7987bcb085e8f5e1007582480ea`).
It is not archived here; source-data redistribution rights remain unresolved.
The explicit historical `native_axiom_profile_executed=false` field of that
standalone report is unchanged. This work adds separate native reports, not a
rewritten historical observation.

An attempted direct native [linear-system](LINEAR_SYSTEM_0.1.md) assertion using
the actual local pinned design was refused during schema validation:
16 × 7 raw design exceeds the 8-row limit (`maxItems=8` at matrix).
The actual 7 × 7 exact normal-equation matrix was also refused:
a rational numerator exceeds the literal cap (`maximum=1000000000`;
maximum actual matrix numerator 2553151559929). These are input-scope
refusals, not failed mathematical proofs. Neither dimension nor literal bounds
are broadened. No native regression coefficient solve, no source-row
redistribution and no inference about supported general regression accuracy.

## Exact operands and source binding

Report SSE = a/b, with a = 32125131390950560254200197794875264237325,
b = 38407708601254346822932301995747976; SST = T = 185008826.
Define P = b × T and A = P − a. Since 0 < A < P, the exact R-squared
is A/P = 1 − SSE/SST. The new native expressions construct **P and A from
the SSE and SST operands**, not from a precomputed R-squared or margin
literal. The regression test also independently checks that A/P equals the
prior report's exact fraction.

For a 15-decimal printed value m/10^15, its neighboring midpoints are
(2m−1)/S and (2m+1)/S, where S = 2 × 10^15. Strict membership in this
rounding interval requires both integer differences SA − (2m−1)P
and (2m+1)P − SA to be positive. Subtract one and check nonnegativity:
for an integer d, d−1 ≥ 0 is equivalent to d > 0. No floating-point
comparison or tie-resolution assumption is involved.

As in the existing [Pearson constant certificate example](PEARSON_NORMAL_ROUNDING_EVIDENCE.md),
large exact integers are represented as sums of bounded base-10^8 limbs
multiplied by powers of that base, using existing add/mul/pow AST operators.
Every literal is within the existing 1e9 bound and every exponent within
0–8. The statements are degree-zero polynomials in a dummy variable t on [0,1];
one whole closed leaf with a single coefficient is sufficient for a positive
constant, while t=0 is an exact negative witness. The existing independent
integer-pair certificate verifier recomputes the expression, leaf coefficients
or witness against the original pinned assertion. No certificate producer runs.
There are no new production profiles, package code, network or CI changes.

Frozen pure integer proof design and hand-constructed certificates predate
native checking: [frozen-design.json](../examples/longley-native-rounding/frozen-design.json)
SHA `c05aa31b3e60dc7a48e3e011529d6f726af37433debb63660dd6aa6210bb4716`.
The test independently derives midpoint distance using Fraction rather than the
fixture generator's integer arithmetic, and separately evaluates all asserted
constant-tree operand products against this source. This test binds the exact
prior report and prior source digest; it does not reacquire or authenticate
the source data.

| Native assertion | Margin after subtracting one | Verified outcome / report SHA-256 |
|---|---:|---|
| Published lower | 1433945238550463831853632633276885747915983 | CERTIFICATE_VALID / ACCEPTED: `ae97009f19aba6e9b2e07f0481e2c1b19a036ca192074a2c993ff75ddf63cd83` |
| Published upper | 12777584916785873834361437506144694315356367 | CERTIFICATE_VALID / ACCEPTED: `9d6e50d811758b68962799982d926249241e0509a298e4b522851540e8330137` |
| Adjacent-higher false lower | −12777584916785873834361437506144694315356369 | CERTIFICATE_VALID / REJECTED: `f90cf50687fe21e6a5de7b11122de1dbc3a5b62ca01d5ce0ecfbf275e05108c1` |

The first two establish rounding of the exact prior SSE/SST calculation
to the [published decimal](https://itl.nist.gov/div898/strd/lls/data/LINKS/v-Longley.shtml)
0.995479004577296. The third is a deliberate synthetic adjacent-higher
value 0.995479004577297, not a changed NIST value. The latter is rejected
because its lower midpoint is strictly above the actual prior exact fraction.

## Actual independent certificate replay

From an authorized AXIOM checkout, using the existing native CLI:
```sh
python -m axiom.bernstein_certificate verify examples/longley-native-rounding/longley-adjacent-higher-false-lower-assertion.json \
  --input-sha256 f7d58f401055e09c6f8a696b18e7a858a8f889dfae126eb9f203878c682999a7 \
  --schema-sha256 ede1a57b7da8d7cf8d4736fb1fabdd2a4becb7d790c49a72da8cf9a498f0a9af \
  --certificate-schema-sha256 9cf041aa918c3a7e2dffbc58e0eb5567725d9f21747ff7743905683b54848f23 \
  --certificate examples/longley-native-rounding/longley-adjacent-higher-false-lower-certificate.json \
  --certificate-sha256 3d3fc0cc7dd66c3e0f9e66f01f855bd2ea0faace15393a32d976923251122b5b > longley-adjacent-higher-false-lower-local.json
cmp longley-adjacent-higher-false-lower-local.json examples/longley-native-rounding/longley-adjacent-higher-false-lower-report.json
python -m axiom.bernstein_certificate verify examples/longley-native-rounding/longley-published-lower-assertion.json \
  --input-sha256 6713f59759fe0f80f9f07e35c1f14ee798582894d457c88889fcec57861ed675 \
  --schema-sha256 ede1a57b7da8d7cf8d4736fb1fabdd2a4becb7d790c49a72da8cf9a498f0a9af \
  --certificate-schema-sha256 9cf041aa918c3a7e2dffbc58e0eb5567725d9f21747ff7743905683b54848f23 \
  --certificate examples/longley-native-rounding/longley-published-lower-certificate.json \
  --certificate-sha256 894c953aaa088292e458b8971ee391b1acd02ba04c3335d539983fc9193bddf9 > longley-published-lower-local.json
cmp longley-published-lower-local.json examples/longley-native-rounding/longley-published-lower-report.json
python -m axiom.bernstein_certificate verify examples/longley-native-rounding/longley-published-upper-assertion.json \
  --input-sha256 3f27bfa5d4aced87b28e0848d80d936c02cd711f4ea745f489b06073657298c9 \
  --schema-sha256 ede1a57b7da8d7cf8d4736fb1fabdd2a4becb7d790c49a72da8cf9a498f0a9af \
  --certificate-schema-sha256 9cf041aa918c3a7e2dffbc58e0eb5567725d9f21747ff7743905683b54848f23 \
  --certificate examples/longley-native-rounding/longley-published-upper-certificate.json \
  --certificate-sha256 d6766355cd760c13f7dc1cf61f561b4e8d9e5a838f86043798445c3af6c9f3ab > longley-published-upper-local.json
cmp longley-published-upper-local.json examples/longley-native-rounding/longley-published-upper-report.json
```

The focused ordinary regression tests replay all three exact native reports
with the producer forbidden, check the exact independently pinned source and
design against the constant AST operands and Fraction midpoint distance,
reject repinned corrupt accepted leaf/root or negative-witness values, and
refuse a wrong assertion pin. An accepted negative-certificate verification is
not acceptance of the false decimal. No scientific truth, canonical knowledge
promotion, statistical inference, external peer review or producer
authentication is established by these checks.
