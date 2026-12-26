# Exact rational linear-system verification (0.1)

AXIOM can independently check an explicit small linear system **Ax=b over Q** and a literal claim `CONSISTENT`, `INCONSISTENT`, or `UNIQUE`. The checker does not approximate floating-point rank, infer scientific models from prose, or calculate a complete family of solutions.

## What the evidence means

| Evidence kind | Exact test | Established fact |
|---|---|---|
| `particular_solution` | All entries of Ax equal b | CONSISTENT |
| `inconsistency_dual` | yᵀA=0 and yᵀb≠0 | INCONSISTENT |
| `two_distinct_solutions` | Ax=b, Az=b and x≠z | MULTIPLE_SOLUTIONS |
| `unique_solution` | Ax=b and an independently verified rank(A)=n where A has n columns | UNIQUE |

An inconsistency dual is decisive because any solution would imply yᵀb=yᵀAx=0, contradicting the nonzero exact value. Full column rank means the nullspace over Q is trivial, so any two solutions must coincide; the particular solution also establishes existence. These are exact mathematical implications in the declared field, not statistical inference.

An established fact may refute the explicitly claimed fact. A dual witness refutes CONSISTENT and UNIQUE; a solution refutes INCONSISTENT; two distinct solutions refute UNIQUE. A particular solution alone establishes consistency but is `INCONCLUSIVE` for a UNIQUE claim. The report distinguishes that limited established fact from the unestablished original claim. Invalid evidence, a failed or incomplete full-column-rank check, missing evidence or resource exhaustion never produces a decisive original claim. A valid certificate of lower rank does not substitute for the explicit two distinct solutions required by this profile's uniqueness refutation route.

## Reproduce an exact check

The sample overdetermined 3×2 rational system has x=(3/2,−2) and b=(−1,3,−1/2), and selected nonzero determinant −1/3. Its archived exact rank certificate is independently verified by the [matrix rank checker](MATRIX_RANK_0.1.md). Supply independently reviewed pins and expected status:

```sh
axiom-linear-system verify examples/linear-system/unique-overdetermined.json \
  --input-sha256 efd27c8b7118d36af63557763881c466832e477b7b17127d1064aa2cb24627db \
  --schema-sha256 3eb8cf51045e31a80f4185990076ffeca7d5bf2462ad8f968b5e77be5f87b54d \
  --evidence examples/linear-system/unique-overdetermined-evidence.json \
  --evidence-sha256 a125aa0e26cfb086c4eaf95b863b593e9837d967ae65d7f86074b56f0ecfae6d \
  --evidence-schema-sha256 34b04e525d1ac2808fb899ddc855e65c8d5a3b61c44034610e4ad7f60fa0e7f6 \
  --rank-schema-sha256 0bf32813fa82374ac7287b86586f44a2e911f01bb4f1b566bf54162d46f21088 \
  --rank-evidence-schema-sha256 e28cbd4dd75b70a7fc5a03b49e0ab39a12310784f899469b24a8d7fce9f168f3 \
  --expect-status ACCEPTED \
  --compare-report examples/linear-system/unique-overdetermined-report.json \
  --report-sha256 626a684e63f49cddae2839fc8165428bbef40055e9073e51f9750929f3691fed
```

A successful replay emits the canonical native report and exits zero. A matched REJECTED result is a successfully checked refutation, not an accepted original claim. Invalid pins, malformed input, unexpected outcome or mismatched saved report fail with exit 2 and no report. A caller may omit both evidence arguments for an explicit no-evidence `INCONCLUSIVE` check.

### Obtain a rank assertion for a new uniqueness certificate

The rank assertion is derived deterministically from the exact original system bytes and exact matrix A, never from a supplied unrelated rank claim. Its identifier embeds the original system SHA-256 and its literal claimed rank is n. The derived assertion is **not proof**. For the example:

```sh
axiom-linear-system rank-assertion examples/linear-system/unique-overdetermined.json \
  --input-sha256 efd27c8b7118d36af63557763881c466832e477b7b17127d1064aa2cb24627db \
  --schema-sha256 3eb8cf51045e31a80f4185990076ffeca7d5bf2462ad8f968b5e77be5f87b54d \
  --rank-schema-sha256 0bf32813fa82374ac7287b86586f44a2e911f01bb4f1b566bf54162d46f21088 \
  > derived-rank.json
cmp derived-rank.json examples/linear-system/unique-overdetermined-rank-assertion.json
```

Use [rank certificate synthesis](RANK_SYNTHESIS_0.1.md) or an independently authored exact matrix-rank certificate for this derived assertion. Put the resulting rank evidence object inside the `rank_evidence` field of the `unique_solution` evidence, together with the exact particular solution and original assertion SHA-256. The system checker itself reconstructs the rank assertion anew, validates all nested evidence structure (even if the supplied solution is invalid), and independently executes rank verification only when the exact solution holds. Its report records actual nested rank source/evidence/report digests and rank decision separately; it does not claim that a nested report hash alone proves rank. This flow refuses to generate a full-column-rank assertion when m<n. No general solution family is inferred.

The [assertion schema](../src/axiom/schemas/linear-system-0.1.schema.json) and [evidence schema](../src/axiom/schemas/linear-system-evidence-0.1.schema.json) define the closed profile. All validation schemas are trusted fixed package bytes, pinned by the caller; no network fetch or arbitrary schema path.

## Actual independent examples and limits

The [frozen independent oracle](../examples/linear-system/frozen-oracle.json) (SHA-256 `8c47d40b87a53c25a591e25f2edd8d40e2978c2d89752d5be2c91e5a155d0a78`) was recorded before implementing the checker. It contains exact Fraction Gauss-Jordan rank(A), rank([A|b]), and direct primal/dual products for 17 cases. Exact source, evidence, derived rank assertion and actual native reports are archived in `examples/linear-system/`. These are exact mathematical controls, not new scientific discoveries.

- Unique overdetermined: ACCEPTED; actual x=(3/2,−2), full-column rank2. Same proof refutes INCONSISTENT.
- Particular only: CONSISTENT accepted, INCONSISTENT refuted, UNIQUE inconclusive. An incorrect solution or absent evidence is a nonproof.
- Inconsistency: y=(−1,2,0), yᵀA=0 and yᵀb=2; ACCEPTED for INCONSISTENT, refutes CONSISTENT and UNIQUE. Invalid dual is a nonproof.
- Underdetermined: explicit x=(2,2,0), z=(1,1,2), both satisfy b=(2,4). Refutes UNIQUE, accepts CONSISTENT, refutes INCONSISTENT; identical points do not prove multiplicity.
- A valid rank1 certificate against a claimed full-column rank2 is not a uniqueness proof. A dense independently known full-rank 8×8 whose exact rank checker exceeds its intermediate bit cap also yields INCONCLUSIVE without a full-column-rank proof or established unique fact.

Scope is 1–8 equations and unknowns, canonical reduced rational pairs `{num,den}`, numerator magnitude and positive denominator ≤10⁹, each source/evidence/schema at most 64 KiB, direct exact arithmetic intermediates at most 1024 bits and 4096 operations. Nested rank uses its independent limits unchanged. Structural violations fail closed, mathematical invalidity or resource exhaustion remains nonproof. Independent test oracles also cover 180 generated rational systems. Tests execute the native CLI function in process and the pure checker, not a separately installed process launch. No public API, numerical conditioning, population/empirical inference, authenticity, canonical authority, solver completeness, or general solution family is established.
