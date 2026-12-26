# Synthesize exact evidence for bounded rational affine implications

The [independent linear implication verifier](LINEAR_IMPLICATION_0.1.md) checks an explicit nonnegative combination and feasible rational witness, or a genuine feasible counterexample. This tool searches for such evidence in a narrower supported subset and **always invokes that existing independent verifier before making a decisive report**.

## Exact elimination and proof discovery

The input is the same `AXIOM-LINEAR-IMPLICATION/0.1` with rational affine premises pᵢ≥0 and conclusion g≥0. The synthesis profile supports at most three formal variables and six premises (the verifier remains wider). It rejects unsupported source syntax and leaves a valid but wider assertion inconclusive.

1. Independently search for a feasible rational premise assignment using exact Fourier–Motzkin elimination. For each variable, retain zero-coefficient rows; eliminate it from every positive/negative coefficient pair: for a>0, b<0, add (−b) times the positive row to a times the negative row. Both coefficients are positive. Exact rational back-substitution reconstructs a point, using a midpoint between distinct finite bounds; an equal bound is feasible only when both sides are nonstrict, and one-sided strict bounds take one rational unit into the open side. Directly evaluate the original premises at the resulting point. If no feasible witness is obtained, do not claim a vacuous implication proof.
2. Repeat elimination on premises and strict −g>0. A projected row is strict if either combined input row is strict. An exact constant contradiction is c<0 for a nonstrict row or c≤0 for a strict row. A feasible reconstructed point is a candidate counterexample, directly evaluated on the original rows.
3. Track a vector of nonnegative provenance multipliers with every row. If the negated-goal system has a constant contradiction, its row has form Σλᵢpᵢ−αg=c≤0. Since the premises have a separately checked feasible assignment, α must be positive; a zero value cannot establish a nonvacuous proof. Thus g=Σ(λᵢ/α)pᵢ+(−c/α), with nonnegative weights and constant slack. This gives a candidate combination certificate, not authority to mark it accepted.
4. Materialize the exact `AXIOM-LINEAR-IMPLICATION-EVIDENCE/0.1` artifact and call the existing verifier under the pinned assertion and schema bytes. Only its independently verified ACCEPTED or REJECTED outcome, including direct original witness evaluation and nonvacuity, is released. The synthesis report embeds the evidence and exact verifier report with their canonical byte digests.

This is exact arithmetic for this explicitly declared rational affine fragment, **not** a general solver or completeness claim. A capped search or oversized generated evidence remains INCONCLUSIVE. No proof arises from incomplete elimination or sampling.

## Bounds and output

At most 128 rows per projected stage; check the full prospective row count before allocation and do not silently omit rows. Shared synthesis bound: 65,536 arithmetic operations, 4096-bit reduced rational numerator/denominator; the subsequent independent verifier has its own bounds. The evidence literal numerator magnitude and denominator must each fit 10⁹. An otherwise feasible domain may have no witness representable by the fixed evidence bounds; return INCONCLUSIVE. Inputs and schemas each ≤64 KiB, report ≤512 KiB. No partial evidence, witness or verifier report is released on exhaustion, unsupported dimensions or absent nonvacuous premise witness.

An optional caller-chosen `--evidence-output` atomically publishes the complete canonical evidence in that directory only on a decisive outcome, never overwriting an existing file or symlink leaf. No file is emitted on INCONCLUSIVE. A standalone output is still evidence from a bounded local computation, not producer authentication, scientific truth or canonical admission.

## Actual example

The premises x−1/3≥0 and y+1/2≥0 imply (3/2)x+(2/3)y≥0. The synthesis tool finds exact weights 3/2 and 2/3, slack 1/6 and feasible boundary point (1/3,−1/2). The native verifier independently evaluates both premises as zero and the conclusion as 1/6.

Install `python -m pip install -e .`; choose a fresh output directory and keep independently reviewed source/schema pins.

```sh
work=$(mktemp -d)
axiom-linear-synthesize examples/linear-synthesis/two-dimensional.json \
  --input-sha256 2c3ed0e6f84069c21365f6f373e9b71c4a797d00891cdeedea793f8969e67362 \
  --schema-sha256 3957250c96adc752941255a0e8ae24760c99d4ef5ddb00c94f47f87b4b6cde02 \
  --evidence-schema-sha256 219a2328a59416285f4fc525326fcc2b21ff6b0d6cde0cf482d38500c8c845f4 \
  --expect-status ACCEPTED --evidence-output "$work/evidence.json" > "$work/synthesis.json"
axiom-linear-implication examples/linear-synthesis/two-dimensional.json \
  --input-sha256 2c3ed0e6f84069c21365f6f373e9b71c4a797d00891cdeedea793f8969e67362 \
  --schema-sha256 3957250c96adc752941255a0e8ae24760c99d4ef5ddb00c94f47f87b4b6cde02 \
  --evidence-schema-sha256 219a2328a59416285f4fc525326fcc2b21ff6b0d6cde0cf482d38500c8c845f4 \
  --evidence "$work/evidence.json" \
  --evidence-sha256 2c8bb5aa4b0cb2678ac7aac26f83001e20d40be873b4b4f94df17feb577ee944 \
  --expect-status ACCEPTED
```

Actual synthesis report SHA-256 `96c564f83cf10565b8fc199cf3e57c377e48105af026418434064a3a565b4901`; independent verifier report SHA `a48db6b96cb75dba795f076c117f71dee4bca5091e72fa72ac4cf874382737e9`. Recompute exact synthesis bytes with `--compare-report "$work/synthesis.json" --report-sha256 96c564f83cf10565b8fc199cf3e57c377e48105af026418434064a3a565b4901` (omit evidence output if already exists).

Other examples exercise strict boundary equality, genuine open-interval refutation, unbounded one-sided domains, contradictory premises, unsupported width, evidence literal exhaustion and actual default projected-row cap. Exit 0 means the explicitly independently expected status matched, including INCONCLUSIVE if specified; malformed input, wrong pin, unmet expectation or output collision exits 2 without a success report.
