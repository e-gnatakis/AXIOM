# Bounded exact rational linear-system evidence synthesis (0.1)

The [independent system checker](LINEAR_SYSTEM_0.1.md) verifies explicit Ax=b consistency, inconsistency or uniqueness over Q. This tool constructs evidence automatically, without trusting the elimination result as a proof. It publishes only a decisive certificate actually accepted by the independent checker (including a checked refutation of an incorrect original claim).

## Exact synthesis and independent gate

1. Perform bounded rational row reduction on the augmented matrix `[A | b | I_m]`, tracking the same row operations on the identity matrix. This yields an explicit row transformation E as intermediate computation.
2. If a resulting row has all-zero coefficient entries and nonzero right-hand side, use the corresponding original row transformation y as the candidate dual. The independent checker evaluates yᵀA and yᵀb against the original pinned bytes, not the producer's reduced matrix.
3. Otherwise set free coordinates to zero and obtain a particular solution from the pivot rows. For a CONSISTENT or INCONSISTENT claim this is sufficient evidence. For a UNIQUE claim with a free coordinate, additionally set the first free coordinate to one and compute the corresponding pivot coordinates; the independent checker verifies both explicit distinct solutions against the original system. A second solution refutes uniqueness.
4. For a UNIQUE claim with no free coordinate, reconstruct the full-column-rank assertion for the original pinned A, run the [independently checked rank synthesis](RANK_SYNTHESIS_0.1.md), and submit the particular solution and nested rank certificate to the original system checker. No uniqueness evidence is released when rank synthesis is incomplete or when the independent checker cannot verify it.

This produces scoped evidence, not a complete parametric solution family. Intermediate E and candidate rank are not proofs and are not published as standalone evidence.

## Reproduce an actual workflow

The sample 3×2 overdetermined system previously required a manually supplied rank certificate. Synthesis now constructs the exact particular solution x=(3/2,−2) and the original full-column-rank certificate. All pins must be reviewed independently.

```sh
axiom-system-synthesize examples/linear-system/unique-overdetermined.json \
  --input-sha256 efd27c8b7118d36af63557763881c466832e477b7b17127d1064aa2cb24627db \
  --schema-sha256 3eb8cf51045e31a80f4185990076ffeca7d5bf2462ad8f968b5e77be5f87b54d \
  --evidence-schema-sha256 34b04e525d1ac2808fb899ddc855e65c8d5a3b61c44034610e4ad7f60fa0e7f6 \
  --rank-schema-sha256 0bf32813fa82374ac7287b86586f44a2e911f01bb4f1b566bf54162d46f21088 \
  --rank-evidence-schema-sha256 e28cbd4dd75b70a7fc5a03b49e0ab39a12310784f899469b24a8d7fce9f168f3 \
  --expect-status ACCEPTED \
  --evidence-output new-system-evidence.json \
  --compare-report examples/system-synthesis/unique-overdetermined-report.json \
  --report-sha256 a78825ce6f65fe1b7db586875e5dc2e61b8f86bbc28f84b8b883e78e7be938b7

axiom-linear-system verify examples/linear-system/unique-overdetermined.json \
  --input-sha256 efd27c8b7118d36af63557763881c466832e477b7b17127d1064aa2cb24627db \
  --schema-sha256 3eb8cf51045e31a80f4185990076ffeca7d5bf2462ad8f968b5e77be5f87b54d \
  --evidence new-system-evidence.json \
  --evidence-sha256 a125aa0e26cfb086c4eaf95b863b593e9837d967ae65d7f86074b56f0ecfae6d \
  --evidence-schema-sha256 34b04e525d1ac2808fb899ddc855e65c8d5a3b61c44034610e4ad7f60fa0e7f6 \
  --rank-schema-sha256 0bf32813fa82374ac7287b86586f44a2e911f01bb4f1b566bf54162d46f21088 \
  --rank-evidence-schema-sha256 e28cbd4dd75b70a7fc5a03b49e0ab39a12310784f899469b24a8d7fce9f168f3 \
  --expect-status ACCEPTED
```

The evidence destination must not exist. Publication is atomic and never overwrites an existing file. `INCONCLUSIVE` produces no file even when an output destination is requested. Malformed input, wrong pins, unexpected status or altered saved report fail with exit 2 before publication. A successful REJECTED outcome is a valid certificate refuting the original mathematical claim, not proof of that claim.

## Actual frozen cases and boundaries

The [independent pre-implementation oracle](../examples/system-synthesis/frozen-oracle.json) (SHA-256 `150a7d0acb276629ae3a829f1f5893ecf2fdb9fcfa362dc7b476546cbfa402cd`) records exact Fraction rank(A), rank([A|b]) and hand-derived original primal/dual vectors for 15 cases. All 11 decisive cases actually matched the frozen predicted witness and independent verification; four known mathematical facts remained unverified because of the deterministic producer's bounds. The source paths, exact source pins and oracles are recorded in the manifest; actual synthesis reports and decisive evidence are archived in `examples/system-synthesis/`.

- Unique overdetermined, including a previous particular-only uniqueness nonproof: actual independent full-column-rank certificates and ACCEPTED outcomes. Particular-only claims check consistency or refute inconsistency without unnecessary rank proof.
- Contradictory system: exact y=(−1/2,1,0) with yᵀA=0 and yᵀb=1. Inconsistency ACCEPTED, conflicting consistency/uniqueness claims REJECTED.
- Underdetermined system: free-coordinate zero x=(2,2,0), first free-coordinate one z=(3/2,3/2,1). Both satisfy Ax=b; uniqueness REJECTED. Zero matrices exercise zero-row and zero-rank cases.
- Known consistent one-variable and inconsistent two-row controls require a deterministic primal or dual literal of magnitude 10¹⁸, beyond the permitted evidence literal bound. `INCONCLUSIVE`, no artifact; this is not proof that all alternative certificates are impossible.
- Two dense known unique 8×8 systems exhaust the producer's exact intermediate-bit cap before rank synthesis, so no uniqueness evidence is emitted.

A separate **post-implementation boundary control** (not in the frozen oracle) is the [dense known unique 8×8 system](../examples/system-synthesis/rank-synthesis-gate-limit.json), SHA-256 `3e3638c67821eaef32638facd10c87e68dd0870a6be6053f7a3d067d9bb495de`. Exact augmented RREF completes in 1508 operations, but the actual independent rank verifier exhausts its bit limit inside rank synthesis. System synthesis returns `INCONCLUSIVE` with no candidate, established fact or final system-check report. Exact result SHA-256 `41cbcdc23a0c7ec189f187aa11e92b8554b46ac48ac1cc578390f943a70c6b37`. This is a real nested acceptance-gate failure, not only a mocked rejection.

The scope is 1–8 equations and unknowns, canonical rational literals with absolute numerator and positive denominator ≤10⁹, each source/evidence/schema at most 64 KiB, report at most 128 KiB. Producer uses exact Fraction operands/retained values at most 1024 bits and at most 8192 arithmetic operations, with bounded temporary products; rank and system verifiers retain their own independent caps. Literal or resource exhaustion, missing decisive nested rank evidence or failed independent system verification produce explicit nonproof with **no evidence artifact**. The tests independently check 160 further rank/augmented-rank and original row-transform cases, actual native re-verification and CLI function publication/replay without new process launches. No numerical conditioning, empirical claim, public API, authority, completeness or general solution family is claimed.
