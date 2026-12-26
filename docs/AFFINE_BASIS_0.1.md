# Exact rational affine solution-basis verification (0.1)

AXIOM can independently check a supplied complete solution family of a bounded linear system Ax=b over the rational field Q. The literal assertion supplies a particular vector x₀ and an n×k matrix N whose columns are claimed to be an **independent basis** of the nullspace. The claim is that all and only solutions are x=x₀+Nt, with t in Qᵏ, and that the k parameters are independent. This is not numerical approximation, automatic basis synthesis, or inference about experimental data.

## Why the checks establish the claim

1. Independently evaluate Ax₀=b and every entry of AN=0 over Q. Hence x₀ is a solution and every supplied direction lies in the kernel.
2. Independently verify rank(A)=n−k with the [exact matrix rank checker](MATRIX_RANK_0.1.md). Rank-nullity establishes dim ker(A)=k.
3. Independently verify rank(N)=k, which means the k columns are independent. They already lie in ker(A), whose dimension is k, so they span it. Every other solution y has A(y−x₀)=0 and therefore y−x₀=Nt. Conversely any such x satisfies Ax=b.

The rank certificates use actual nonzero minors and exact factorization checks, not an unreviewed ranking output. When k=0, N must have exactly n empty rows; its rank is zero by convention and no N rank backend is executed. A valid rank(A)=n certificate and particular solution then establish the singleton solution family.

A direct nonzero residual or non-null direction refutes the proposed family. If required rank n−k exceeds the dimension bound min(m,n), the claim is impossible by that bound alone. A **valid independent certificate** for a different rank of A or N refutes the asserted independent-basis claim; a malformed, invalid, missing or resource-limited certificate does not. One exact refutation suffices even if the other rank certificate is missing or inconclusive. The checker accepts only when all required rank checks and both direct checks succeed. A partial set of valid checks is not a full family proof.

## Actual reproducible workflow

The example has rank(A)=2 for an explicit 3×4 rational matrix. The proposed independent nullspace basis has two columns `(-1/2,-1/2,1,0)` and `(-1,1/2,0,1)`. It is one of infinitely many possible coordinate descriptions: a second archived accepted case shifts the particular solution within the family and applies an invertible two-dimensional change of basis.

```sh
axiom-affine-basis verify examples/affine-basis/complete-nullity-two.json \
  --input-sha256 ec619e347bc2ae5d23df8dd12862f6dedad00cb9deddd4b52a2eac025f44538b \
  --schema-sha256 5147555c78ab7b14f206afe064b36e117ce48eb51ef3eb27c1e0b65d4d2090f9 \
  --evidence examples/affine-basis/complete-nullity-two-evidence.json \
  --evidence-sha256 cbdadbcd5ae77730b283d056f96f55c470b69f5d5a01a3ec71b65384e74f87da \
  --evidence-schema-sha256 a331f8e713c061bc8be4e5ee974c4060557afc4940658bc024333852d8f08dae \
  --rank-schema-sha256 0bf32813fa82374ac7287b86586f44a2e911f01bb4f1b566bf54162d46f21088 \
  --rank-evidence-schema-sha256 e28cbd4dd75b70a7fc5a03b49e0ab39a12310784f899469b24a8d7fce9f168f3 \
  --expect-status ACCEPTED \
  --compare-report examples/affine-basis/complete-nullity-two-report.json \
  --report-sha256 948b2a93edb73128350c6aefe753a898f6e0c107a766abca124d9a3978f3f83e
```

A successful replay emits the canonical native report and exits zero. A matched REJECTED outcome is a successful refutation, not proof of the original claim. Invalid input, malformed evidence, wrong pins, unexpected status, altered saved report fail with exit 2 and no report. Supply independently reviewed pins; omit both evidence arguments to perform direct checks without a rank certificate (a direct counterexample can still refute).

### Obtain the bound rank assertions

The checker deterministically derives these from the original full assertion, with identifiers containing its exact SHA-256, explicit matrix bytes, and literal claimed rank. It does not accept a replacement rank assertion from a received evidence object. The derived assertion itself is not proof:

```sh
axiom-affine-basis rank-assertion examples/affine-basis/complete-nullity-two.json \
  --input-sha256 ec619e347bc2ae5d23df8dd12862f6dedad00cb9deddd4b52a2eac025f44538b \
  --schema-sha256 5147555c78ab7b14f206afe064b36e117ce48eb51ef3eb27c1e0b65d4d2090f9 \
  --rank-schema-sha256 0bf32813fa82374ac7287b86586f44a2e911f01bb4f1b566bf54162d46f21088 \
  --matrix A > rank-a.json
cmp rank-a.json examples/affine-basis/complete-nullity-two-rank-a-assertion.json
```

Repeat with `--matrix N` and compare to the N assertion when k>0. Supply independent rank certificates via [rank certificate synthesis](RANK_SYNTHESIS_0.1.md) or an explicitly constructed certificate, in the closed evidence object's `rank_a_evidence` and `rank_n_evidence` fields (null if unavailable; rank-N must be null for k=0). The verifier derives both sources again, checks all provided nested structure and identity before direct or rank execution, and records actual rank decision/report digests separately. A direct refutation need not execute the prepared rank backend, and the report marks it `NOT_RUN`. No claim of independent rank from metadata alone.

The [assertion schema](../src/axiom/schemas/affine-solution-basis-0.1.schema.json) and [evidence schema](../src/axiom/schemas/affine-solution-basis-evidence-0.1.schema.json) identify the literal profile. Schema bytes are trusted fixed package artifacts, independently pinned by the caller.

## Actual verified example scope and limits

The [independent frozen oracle](../examples/affine-basis/frozen-oracle.json) (SHA-256 `acccf50738e9c0a2bb1a010e4249f3ac457c0ee4e04866c0f4dd0e088bfc22c3`) was generated before implementing the checker. It records exact Fraction Gaussian ranks A, [A|b], N, nullity and original direct products. Actual source, nested rank assertion/evidence and report artifacts are archived in `examples/affine-basis/`.

- Complete nullity-2 family and alternative basis: ACCEPTED. Same exact solution set with different coordinate descriptions.
- Invalid particular and invalid direction: REJECTED by direct exact residual. No rank certificate needed.
- Dependent directions and insufficient/too many directions: REJECTED by actual independently verified rank mismatch. A failed certificate alone would not establish this.
- Missing rank-A, missing rank-N, no evidence, invalid rank-N certificate: INCONCLUSIVE. Direct products and any genuine scoped rank result do not establish completeness.
- Empty basis for full-column-rank system: ACCEPTED. Empty basis for lower-rank system: REJECTED by independently verified lower rank; impossible dimension bound: REJECTED directly.
- Dense independently known full-rank 8×8 whose exact rank verifier hits the bit cap: INCONCLUSIVE, no complete-family claim. Additional test exercises actual rank-N resource exhaustion even with A's rank zero proved; no complete-family claim.

Scope is 1–8 equations/unknowns and 0–n (n≤8) proposed basis columns; canonical reduced rational pairs `{num,den}`, absolute numerator and positive denominator ≤10⁹, each source/evidence/schema at most 64 KiB, direct exact arithmetic intermediates at most 1024 bits and 4096 operations. Nested rank uses its independent caps unchanged. Direct resource exhaustion produces no partial direct proof/refutation. Tests include 100 generated complete rational families and 40 direct refutations with independently computed rank and products, actual rank synthesis interoperation, both rank boundaries and exact direct CLI function replay. No separate process launch, public API, scientific/empirical inference, authenticity, canonical authority, numerical conditioning or automatic basis synthesis is claimed.
