# Bounded exact rational rank certificate synthesis (0.1)

The [independent matrix rank checker](MATRIX_RANK_0.1.md) checks both a nonzero minor and a factorization. This tool constructs that evidence automatically from a pinned, explicit rational matrix. It is not a trusted numerical rank estimator or a complete proof search engine.

## What the producer does

1. Perform deterministic exact rational forward elimination, selecting the first available nonzero pivot in each column. Keep original row identities through swaps. Sort the original selected row indices I; columns J are selected in ascending order. The selected original minor B=A[I,J] is square.
2. Form U from the selected original columns A[:,J]. Solve B V=A[I,:] using separate exact rational Gauss-Jordan elimination on the augmented matrix. The candidate factors are U and V, not reduced-row approximations. The zero-rank case uses empty column/row factors and empty minor indices.
3. Send canonical candidate evidence bytes and the original source/schema bytes to the existing independent verifier. It recomputes the nonzero minor using integer Bareiss and evaluates A=UV element by element. **No certificate or verified rank is released unless the independent verifier actually returns a valid decisive result.** A verified rank different from the explicitly claimed rank is a valid refutation.

Producer literals must satisfy the original evidence contract (canonical reduced `{num,den}`, magnitude and positive denominator ≤10⁹). Temporary exact Fraction products are bounded by twice the 1024-bit operand cap, retained values at most 1024 bits. At most 8192 arithmetic operations; source/schema/evidence each at most 64 KiB, report at most 128 KiB. Independent verifier retains its own separate, stricter resource bounds. A feasible alternate certificate may exist even when this deterministic choice exceeds a bound: the tool returns `INCONCLUSIVE` rather than claiming impossibility. No partial rank, witness, certificate or verification report is published on that result.

## Actual reproducible workflow

The following worked example requires the base package only and caller-reviewed exact pins. It uses a 4×4 rational matrix whose first pivot requires a row swap, whose second selected column skips a dependent column, and whose nontrivial exact factors include −5/2 and 3/2. The selected original I=[0,1], J=[0,2] minor has determinant −2.

```sh
axiom-rank-synthesize examples/rank-synthesis/pivot-swap-nontrivial-factor.json \
  --input-sha256 6177aefc360bd26098afe8eda9be01696cfd1ce1cd3151e1f61f6a44d6a2bf44 \
  --schema-sha256 0bf32813fa82374ac7287b86586f44a2e911f01bb4f1b566bf54162d46f21088 \
  --evidence-schema-sha256 e28cbd4dd75b70a7fc5a03b49e0ab39a12310784f899469b24a8d7fce9f168f3 \
  --expect-status ACCEPTED \
  --evidence-output new-rank-evidence.json \
  --compare-report examples/rank-synthesis/pivot-swap-nontrivial-factor-report.json \
  --report-sha256 9b36c54dce6922069440879e3520d80e3f9a5bcb0d15e0c87a703b9a18f1869c

axiom-matrix-rank examples/rank-synthesis/pivot-swap-nontrivial-factor.json \
  --input-sha256 6177aefc360bd26098afe8eda9be01696cfd1ce1cd3151e1f61f6a44d6a2bf44 \
  --schema-sha256 0bf32813fa82374ac7287b86586f44a2e911f01bb4f1b566bf54162d46f21088 \
  --evidence new-rank-evidence.json \
  --evidence-sha256 2421b39e39d7515b661ea3ac39d539ff2a37ecb64ab08de82b2ef81162bf9fc8 \
  --evidence-schema-sha256 e28cbd4dd75b70a7fc5a03b49e0ab39a12310784f899469b24a8d7fce9f168f3 \
  --expect-status ACCEPTED
```

The evidence destination must not already exist. Publishing is atomic and never overwrites an existing file. On `INCONCLUSIVE`, no file is created, even if an output path is supplied. Wrong pins, malformed input, unexpected outcome or mismatched saved report fail with exit 2 before publication. A successful `REJECTED` result publishes the valid certificate of a different exact rank, not evidence proving the original assertion.

## Verified example cases

The [frozen independent oracle](../examples/rank-synthesis/frozen-oracle.json) was prepared before writing the synthesis implementation. SHA-256 `a074e86dbd76f8ddbeb9988aa46613e3ee48526c1d120d13812eebfa32ba0c99`. It uses independent Fraction row reduction, signed permutation determinant and Cramer's rule, recorded from both previously pinned original examples and new assertions. The native producer actually reproduced the exact predicted factors for all six decisive cases; tests also compare 120 additional independent rational rank and Cramer factor oracles.

| Case | Outcome | Verified rank / reason | Synthesis report SHA-256 |
|---|---|---|---|
| Pivot swap, nontrivial exact factor | ACCEPTED | 2 | `9b36c54dce6922069440879e3520d80e3f9a5bcb0d15e0c87a703b9a18f1869c` |
| Same matrix, false claim rank 3 | REJECTED | 2 | `faeda8d3166469952c8c9426b8ae7cc0c9c3d150463f6f633377a7f3bf0350ef` |
| Known rank1, selected factor requires 10¹⁸ | INCONCLUSIVE | `factor_literal_limit` | `edfd58501f27e8a1464db78116c2f8bc67c4c2d16c31ee98846b82f63c3d134d` |
| Zero | ACCEPTED | 0 | `aa6424fde83adc29b9748a5e4b16f46c9c378fa417732c872ab04943ce02e09b` |
| Zero, false claim rank 1 | REJECTED | 0 | `a8a7a128ba9255dc100c30589c19588731859f3db965cacdeabd215797ea2094` |
| Rectangular | ACCEPTED | 2 | `6fd06494dacbe93366727647deeb676070be1ce705c22ab3923f9e8658f3dbaf` |
| Dense known rank8 | INCONCLUSIVE | `elimination_bit_limit` | `baaae81f3ebb2852a80600dd1416275ab1f8a94d921fb56465d56b07f6059701` |
| Full rank, pivot swap | ACCEPTED | 3 | `ca4f1938ca984f5dd4610ac42d2abc4d0fc6aab824138d4ad8e4cd17e9595280` |

A separate **post-implementation boundary control** (not part of the frozen oracle) is the [dense known full-rank matrix](../examples/rank-synthesis/independent-verifier-limit.json), SHA-256 `4f25ac6a453221bcdfc0a8957a7cdaf45a9cccab262e8c6aeedc15082530acd6`. The producer constructs a candidate in 1696 operations, but the actual independent verifier hits `intermediate_bit_limit`, so synthesis returns `INCONCLUSIVE` with no candidate/evidence/rank publication (report SHA-256 `a2d128644c60cf90fca3c18c27237cacea0ffb79f585c87eff1af436c7b1ed11`). This directly demonstrates the independent acceptance gate rather than only a mocked rejection.

Tests exercise the CLI function directly, actual file evidence publication/no overwrite, evidence re-verification and pure native synthesis without file reads or new subprocess launches. No installed-process launch, public API, scientific/empirical inference, authenticity, numerical conditioning or complete solver claim is made.
