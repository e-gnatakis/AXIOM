# Exact rational matrix rank (0.1)

AXIOM can independently check an explicit exact rank assertion for a nonempty matrix with rational entries. This capability is useful in symbolic linear algebra, for example determining how many rows or columns are independent in a small exact matrix. It is not a floating-point rank estimator or a statement about experimental measurement uncertainty.

## Why the certificate establishes rank

For an m×n matrix A over the rational field Q, let a proposed certificate specify an integer r between 0 and min(m,n).

1. Select r distinct rows and r distinct columns. Compute the determinant of their r×r minor independently. If it is nonzero, rank(A) ≥ r.
2. Supply explicit factors U of shape m×r and V of shape r×n. Independently evaluate **every** element of U·V with exact rational arithmetic and compare to A. If A = UV, rank(A) ≤ r.
3. If both succeed, rank(A) = r. If the certificate's verified r differs from the original claimed rank, the original assertion is refuted. A `REJECTED` result is a valid certificate for a different rank, not a failed proof.

The minor is computed using exact integer Bareiss fraction-free elimination with row pivoting after clearing each selected row's denominators. Exact rational determinant recovery accounts for all row scales and swap signs. Factorization uses independent direct rational products and sums, not the determinant elimination. No numerical tolerance, sampled proof, external solver, or producer trust is required.

For rank zero, the minor indices are empty (empty determinant convention 1), U consists of m empty rows, V is an empty array, and the zero-term product must match every entry of A. This accepts only the all-zero matrix.

## Reproduce an exact check

The assertion schema and evidence schema are fixed package artifacts. The caller supplies independently reviewed raw SHA-256 pins, not evidence-provided authority. From the repository root, after installing the base package:

```sh
axiom-matrix-rank examples/matrix-rank/rectangular-rank-two.json \
  --input-sha256 9c3635b8720bed13e34d6a11e6f54b38a812eccf08abaf9847ce5634d447b9f7 \
  --schema-sha256 0bf32813fa82374ac7287b86586f44a2e911f01bb4f1b566bf54162d46f21088 \
  --evidence examples/matrix-rank/rectangular-rank-two-evidence.json \
  --evidence-sha256 262312e91af70e8b68a99bbedbd0bae112c8e8efd2d2e9fe76403f215c943451 \
  --evidence-schema-sha256 e28cbd4dd75b70a7fc5a03b49e0ab39a12310784f899469b24a8d7fce9f168f3 \
  --expect-status ACCEPTED \
  --compare-report examples/matrix-rank/rectangular-rank-two-report.json \
  --report-sha256 d190f596a5d6f114d306abd9042ec2ffe4f5fd5804e9062b1335afa0bd96ddc0
```

A successful replay emits the canonical native report bytes and exits zero. These fixture pins are for the literal checked examples, not trust in arbitrary externally supplied artifacts. See the [assertion schema](../src/axiom/schemas/matrix-rank-0.1.schema.json) and [evidence schema](../src/axiom/schemas/matrix-rank-evidence-0.1.schema.json). Independent report digest and expected status are required for saved replay; changing a report and updating its hash still fails exact recomputation. Omit both evidence arguments for an explicit no-evidence `INCONCLUSIVE` check.

## Actual examples and limits

The independent [frozen Gaussian-elimination and factorization oracle](../examples/matrix-rank/frozen-oracle.json) was recorded before implementing the checker (SHA-256 `8c0151e8890fae21995d13902b572cb8fff27fff2ac94c3cf82236aaf5185fc3`). Actual frozen assertions, evidence and reports are in `examples/matrix-rank/`.

| Case | Outcome | Verified rank | Exact minor determinant |
|---|---|---|---|
| Rectangular rank two | ACCEPTED | 2 | −2/5 |
| Same matrix, claimed rank three | REJECTED | 2 | 4/5 |
| Alternate valid minor | ACCEPTED | 2 | 4/3 |
| Invalid singular minor | INCONCLUSIVE | — | — |
| Invalid factorization | INCONCLUSIVE | — | — |
| Zero matrix, claimed rank zero | ACCEPTED | 0 | 1 (empty convention) |
| Zero matrix, claimed rank one | REJECTED | 0 | 1 (empty convention) |
| Nonzero matrix, zero-rank factorization | INCONCLUSIVE | — | — |
| Pivot-swap full-rank matrix | ACCEPTED | 3 | −11/5 |
| Dense strictly diagonally dominant 8×8 rational matrix | INCONCLUSIVE | — | — |

The last matrix is independently known full-rank but its exact integer intermediate exceeds the 1024-bit cap at operation 469. AXIOM **does not claim the rank was verified**. A structurally valid but wrong certificate, no evidence, or exhausted arithmetic budget is `INCONCLUSIVE` with no partial rank or minor proof. Malformed input, invalid shapes, noncanonical rational literals, out-of-range rank or indices, pin mismatch, or unexpected status fail closed with exit 2, no report.

Scope is 1–8 rows and columns; canonical reduced rational pairs `{num,den}`, integer numerator magnitude and positive denominator ≤10⁹, each source/evidence/schema at most 64 KiB, integer arithmetic intermediates at most 1024 bits and 4096 operations. Arithmetic exhaustion yields no partial proof. The checker validates a supplied rank certificate; it is not a complete rank solver or proof synthesizer. No producer identity, numerical conditioning, empirical claim, canonical authority or scientific discovery is established. No process or external backend is required by this checker. The tests execute the CLI entry point directly in process and the pure native checker, not a separately installed process launch.
