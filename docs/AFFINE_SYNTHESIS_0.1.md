# Bounded exact affine solution-family synthesis (0.1)

AXIOM can now construct a **complete verified affine solution family** from a pinned explicit Ax=b system over Q, without requiring the caller to supply a particular vector or an independent nullspace basis. It can also establish that the source is inconsistent, with a different certificate. This is a bounded exact algebra workflow, not numerical approximation or a claim that arbitrary scientific assertions can be solved.

## What the tool does

1. Start from the exact raw [`AXIOM-LINEAR-SYSTEM/0.1`](LINEAR_SYSTEM_0.1.md) assertion, retaining its original literal claim and SHA-256. Use bounded exact rational RREF with the original row transformation.
2. If the reduced system has a contradiction, construct the exact left dual witness and independently run the original system verifier. A valid contradiction produces `INCONSISTENT_VERIFIED`, `basis_applicable=false`, and a separate dual evidence/report. It **does not** create an empty affine-family proof.
3. Otherwise set all free coordinates to zero to obtain x₀, and construct one explicit nullspace direction per free coordinate (one in that coordinate, zero in the other free coordinates, corresponding negative coefficients in the pivot coordinates). The generated affine assertion copies the original A and b exactly and has a deterministic ID containing the original raw source SHA-256.
4. Construct the exact required rank(A)=n−k and rank(N)=k certificates using the independently checked rank synthesis. For an empty basis k=0, no rank-N backend is run. Execute the entire original [affine basis verifier](AFFINE_BASIS_0.1.md) with both required rank certificates and exact direct Ax₀=b, AN=0 checks. Only its actual ACCEPTED result permits `BASIS_VERIFIED` and publication of the complete family.

A successful basis outcome is separate from the original source claim disposition: if the original claim was UNIQUE but the certified complete family has two parameters, the family is verified and the original claim is REJECTED. A nonzero-nullity family is still consistent, not unique. Inconsistency can satisfy the original INCONSISTENT claim or refute CONSISTENT/UNIQUE. If a candidate or resource bound prevents decisive independent evidence, the result is `INCONCLUSIVE`, the original claim status is `INCONCLUSIVE`, and there is **no** candidate assertion, evidence, basis/dual report, established fact or bundle publication.

## Actual reproducible workflow

This example has an explicitly false original UNIQUE claim for a rank2, 3×4 rational matrix. The tool constructs the complete two-parameter family, independently rechecks it, and returns both `BASIS_VERIFIED` and `REJECTED` (original claim). The caller must independently review source/schema pins and both expected outcomes.

```sh
axiom-affine-synthesize examples/affine-synthesis/nullity-two-refutes-unique.json \
  --input-sha256 721cfe46bb0b2b3a33c9bc8f54bbcbba3e6e6ab44736a5055eb2ee8d60e85a13 \
  --schema-sha256 3eb8cf51045e31a80f4185990076ffeca7d5bf2462ad8f968b5e77be5f87b54d \
  --system-evidence-schema-sha256 34b04e525d1ac2808fb899ddc855e65c8d5a3b61c44034610e4ad7f60fa0e7f6 \
  --basis-schema-sha256 5147555c78ab7b14f206afe064b36e117ce48eb51ef3eb27c1e0b65d4d2090f9 \
  --basis-evidence-schema-sha256 a331f8e713c061bc8be4e5ee974c4060557afc4940658bc024333852d8f08dae \
  --rank-schema-sha256 0bf32813fa82374ac7287b86586f44a2e911f01bb4f1b566bf54162d46f21088 \
  --rank-evidence-schema-sha256 e28cbd4dd75b70a7fc5a03b49e0ab39a12310784f899469b24a8d7fce9f168f3 \
  --expect-status BASIS_VERIFIED --expect-source-status REJECTED \
  --bundle-output new-family-bundle.json \
  --compare-report examples/affine-synthesis/nullity-two-refutes-unique-report.json \
  --report-sha256 9aec9bec551a1d42ab1cfc342d28b6ba38d082f452c6663635e1faa706a1b485
```

The single canonical report is the bundle. It atomically publishes only on a decisive outcome, never overwrites an existing destination, and includes the generated source-bound assertion, evidence, actual native verifier report and independent raw canonical SHA-256 pins. Embedded object bytes are `axiom.exact.encoded(object)+b'\n'`. There is no two-file publication race. A matched saved report is checked by exact independent recomputation before publication; incorrect expectations, malformed source, incorrect pins or altered report fail with exit 2 and no bundle.

For this literal fixture, the generated assertion and evidence are also archived as standalone canonical bytes, so the exact native verifier can run directly on them:

```sh
axiom-affine-basis verify examples/affine-synthesis/nullity-two-refutes-unique-basis-assertion.json \
  --input-sha256 0c45c3c6d72a921fcea81e0340fa72fe398669fd2528882e388da5f6b54ee5e3 \
  --schema-sha256 5147555c78ab7b14f206afe064b36e117ce48eb51ef3eb27c1e0b65d4d2090f9 \
  --evidence examples/affine-synthesis/nullity-two-refutes-unique-basis-evidence.json \
  --evidence-sha256 b69617be5f8bdcaca2c83ee7374c5eed78f3c22f6b1e13b81988b4e080b3a98b \
  --evidence-schema-sha256 a331f8e713c061bc8be4e5ee974c4060557afc4940658bc024333852d8f08dae \
  --rank-schema-sha256 0bf32813fa82374ac7287b86586f44a2e911f01bb4f1b566bf54162d46f21088 \
  --rank-evidence-schema-sha256 e28cbd4dd75b70a7fc5a03b49e0ab39a12310784f899469b24a8d7fce9f168f3 \
  --expect-status ACCEPTED
```

For an inconsistent bundle, independently use its separate `inconsistency_evidence` with the original source and the pinned `axiom-linear-system verify` command. The source assertion is always supplied independently, not inferred from a received bundle.

## Actual frozen cases and scope

The [independent pre-implementation oracle](../examples/affine-synthesis/frozen-oracle.json) (SHA-256 `602da69a6a0999d03079b10a2b3550ecc4625018b9dcdbfbcc0d58567ceb326b`) records exact Fraction rank(A), augmented rank, hand-derived direct particular/nullspace basis and dual products, exact expected generated assertion bytes, original source pins, and expected original claim dispositions. All 18 cases were actually executed; nine complete verified families, four independently verified inconsistencies, and five known-fact resource/literal nonproofs.

- Unique overdetermined and original consistency/inconsistency claims: full-column-rank with empty basis, exact particular; original claim disposition separate. Rank2/nullity1 and rank2/nullity2 systems: complete independently checked basis, including original UNIQUE refutation. All-zero consistent system: full identity basis with rank(A)=0.
- Contradictory systems: exact dual y=(-1/2,1,0) or an explicit zero-row dual; no affine family exists. Original source inconsistency claim accepted or opposite claims refuted.
- Deterministic particular, basis direction and dual coefficient controls each require a literal of magnitude 10¹⁸, beyond the allowed evidence bound. `INCONCLUSIVE` does not prove that no alternate representation/certificate exists.
- Dense independently known unique 8×8 source exhausts augmented elimination. Another genuine dense known unique source completes RREF (1508 operations), but actual rank synthesis reaches the independent rank verifier's intermediate-bit cap; no family proof or candidate is published.

Actual report and candidate evidence/derived assertion bytes are archived for the decisive cases in `examples/affine-synthesis/`; only nonproof reports are archived for cap cases. Independent tests check another 140 generated rational systems by exact independent ranks and direct products, exercise maximum 8×8 empty/full-basis families, actual rank-A nonproof and controlled rank-N/family checker failures, source digest rebinding, exact CLI function replay and single bundle publication/no overwrite.

Scope is 1–8 equations/unknowns; rational entries and produced basis/dual literals are canonical reduced with absolute numerator and positive denominator ≤10⁹. Source/schema/evidence size ≤64 KiB, report ≤256 KiB. Producer uses bounded rational elimination at most 1024 retained bits and 8192 operations, with bounded temporary products. Both independent rank checks and the affine/system checker retain their separate original budgets. No general complete solver guarantee, producer authenticity, canonical authority, numerical conditioning, empirical claim, public API or separately launched installed process is claimed.
