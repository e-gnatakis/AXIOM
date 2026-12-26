# Finite rational grid assertion 0.1

The [integer assertion checker](FINITE_ASSERTION_0.1.md) requires integer
coordinates. For decimal or rational quantities, scaling coordinates and
coefficients can obscure units and invite rounding errors. The new
`axiom-rational-check` checker accepts an explicit **finite rational grid**,
evaluates every applicable assignment with exact rational arithmetic, and
preserves the first concrete counterexample in reduced rational form.

Its semantics are **for every rational coordinate in the declared finite grid
(not all rationals in an interval), if all assumptions hold, the single linear
conclusion holds**. It is not unrestricted quantification over real/rational
numbers or scientific claim verification. Existing finite integer commands,
schemas, plans, records and outputs remain unchanged.

## Actual example: decimal-grid average bound

For a synthetic measurement grid, x is either 0.1 or 0.2 and y either 0.2
or 0.3. The finite selection assumption is x+y ≤ 0.4. The proposed conclusion
is the equally weighted average x/2+y/2 ≤ 0.2. Of four grid points, three
satisfy the assumption and all three satisfy the nonstrict conclusion.
The strict alternative x/2+y/2 < 0.2 is false for two of the three. First exact
counterexample x=1/10, y=3/10 yields 2/5 for the assumption left side and
1/5 for the conclusion. No floating-point operation or numerical tolerance
is involved. A third example replaces the assumption with x+y ≤ 0, so no
assignment is applicable and AXIOM reports INCONCLUSIVE, not vacuous proof.

These are explicit synthetic mathematical examples, not measured physical
data or an empirical result.

```sh
python -m pip install -e .
work=$(mktemp -d)
axiom-rational-check examples/rational-assertion/accepted.json \
  --input-sha256 26d4c788f1e83c56060ddd61d8f5d04386774e52cab84378b457b928ca25a87e \
  --expect-status ACCEPTED
axiom-rational-check examples/rational-assertion/rejected.json \
  --input-sha256 9ca2768e17be847bb12b9834a70e5a7d0bd5bbbf4a7b14f58d81d5d8e2ee36a1 \
  --expect-status REJECTED > "$work/saved.json"
axiom-rational-check examples/rational-assertion/rejected.json \
  --input-sha256 9ca2768e17be847bb12b9834a70e5a7d0bd5bbbf4a7b14f58d81d5d8e2ee36a1 \
  --expect-status REJECTED --compare-report "$work/saved.json"
axiom-rational-check examples/rational-assertion/inconclusive.json \
  --input-sha256 317849f070a7c47a7c10407e77595ebe765d9dde03129603d50d9e6064c993c1 \
  --expect-status INCONCLUSIVE
```

The example pins are only for reproducibility. A received assertion must
have an independently reviewed input digest, exact meaning and stated expected
outcome before using it as evidence. Never derive independence from a pin
provided only by the claimant.

## Input and numerical boundaries

The [strict schema](../src/axiom/schemas/finite-rational-assertion-0.1.schema.json)
defines `AXIOM-FINITE-RATIONAL-ASSERTION/0.1` with exactly:

- `format` and ASCII `claim_id`;
- `variables`: 1–8 distinct ASCII names, each with inclusive rational
  `min`, `max`, and strictly positive `step`. The finite grid is
  min + k·step for integer k from zero to (max-min)/step; the upper
  endpoint must align exactly;
- `assumptions`: 0–32 constraints, interpreted conjunctively;
- `conclusion`: one constraint, evaluated only on applicable assignments.

Each rational literal is exactly `{"num": n, "den": d}` with actual JSON
integers, |n| ≤ 1,000,000,000, 1 ≤ d ≤ 1,000,000,000, gcd(|n|,d)=1.
Zero is exactly 0/1. Negative denominators, unreduced forms, floats,
booleans and noncanonical rationals are refused, not silently normalized.
A constraint uses a nonempty `terms` map from declared variable names to
nonzero rational coefficients, with `op` one of eq/ne/lt/le/gt/ge and
rational `rhs`. The left-hand side is the exact sum of each coefficient
times the corresponding coordinate.

The checker computes all grid cardinalities with exact rational division
and rejects total cardinality over 10,000 before allocating grid points.
Bounds are ordered, steps positive, endpoint alignment exact. Input files are
regular and ≤256 KiB. At most 8 variables, 32 assumptions and 8 terms per
constraint limit computation. Intermediate arithmetic uses Python Fraction
with arbitrary-precision integers, not binary floating point; exact witness
fractions may have larger numerators/denominators than input literal bounds.
No executable expressions, arbitrary code, nonlinear terms, unbounded grids,
network calls or optional solver dependencies are used. This is a local
bounded checker, not a hostile-input resource-isolation service or
guaranteed wall-clock deadline.

## Outcome and saved reports

`AXIOM-FINITE-RATIONAL-RESULT/0.1` records exact input/schema SHA-256,
backend and producer versions, status and counts. `domain` is the full grid
product; `applicable` counts assumption-satisfying assignments;
`satisfying` and `violating` partition those. REJECTED holds the first
counterexample in deterministic declared-variable and ascending-grid order,
with exact normalized rational assignment, assumption left sides and conclusion
left side. ACCEPTED requires a nonempty applicable domain with zero violations.
INCONCLUSIVE means no applicable assignment, not a checker timeout.

Formal assertion establishment is only for the exact finite domain.
`claim_outcome` remains null; `truth_established`, `producer_authenticated`
and `canonical_promotion_authorized` remain false. A completed check exits 0
irrespective of scoped outcome unless an independent expectation is supplied.
Mismatching expectation or saved result and invalid input fail closed with
exit 2 and empty stdout. Saved replay requires separately specified expected
status and reexecutes all arithmetic before comparing every JSON field.
This is a standalone semantics subset with [portable rational CVR export
and replay](RATIONAL_RECORD_0.1.md). Versioned mixed-plan integration and
Library admission still require separately reviewed contracts; never coerce a rational grid into an integer
assertion without a reviewed exact mapping.
