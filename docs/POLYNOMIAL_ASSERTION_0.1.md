# Finite polynomial grid assertion 0.1

The linear integer and rational assertion checkers cannot express products
of variables or powers. The new `axiom-polynomial-check` checker accepts
a separate, explicitly bounded polynomial assertion language. It evaluates
exact rational arithmetic on every point of the declared finite grid.

Semantics: **for every rational assignment in the specified finite grid,
if all polynomial assumptions hold, the single polynomial conclusion
holds**. The language permits bounded nonlinear products and square/cubic/
quartic powers, not arbitrary executable expressions. It does not quantify
over a continuous or unbounded domain, prove a general theorem, or certify an
empirical claim. Existing integer and linear-rational formats and commands
are unchanged.

## Actual example: rectangle area on a finite grid

Let x and y each range over {0, 1/4, 1/2, 3/4, 1}. The selection assumption
is x+y=1; the proposed bound is area x·y≤1/4. These are synthetic
mathematical coordinates, including degenerate rectangles at zero. Of 25
grid points, five satisfy the assumption and all five satisfy the nonstrict
bound. The strict alternative x·y<1/4 is false at one applicable point:
x=y=1/2, area exactly 1/4. A third example replaces the assumption with
x+y=3, so there is no applicable point and AXIOM returns INCONCLUSIVE.
This result establishes the finite-grid bound only, not a general optimization
theorem or measurements.

```sh
python -m pip install -e .
work=$(mktemp -d)
axiom-polynomial-check examples/polynomial-assertion/accepted.json \
  --input-sha256 465a7ca660950779492131a79fc53f3d6d8c868b62b64e0bcbad9a2079079150 \
  --expect-status ACCEPTED
axiom-polynomial-check examples/polynomial-assertion/rejected.json \
  --input-sha256 50c12b0fa0c81942fc110f7fef6fd52425d24d401c3ca5541ad6cae9424adbad \
  --expect-status REJECTED > "$work/saved.json"
axiom-polynomial-check examples/polynomial-assertion/rejected.json \
  --input-sha256 50c12b0fa0c81942fc110f7fef6fd52425d24d401c3ca5541ad6cae9424adbad \
  --expect-status REJECTED --compare-report "$work/saved.json"
axiom-polynomial-check examples/polynomial-assertion/inconclusive.json \
  --input-sha256 7cf7bd9ffc359f2ff29a6ab581b890cac5b70b2b67156f41c6f9e1d0f32b62ca \
  --expect-status INCONCLUSIVE
```

The example pins document reproducible source bytes. A real verification
requires independently reviewed claim identity, grid, polynomial statement,
assumptions, exact input digest and expected status. A digest calculated
only from untrusted submitted data does not establish independence.

## Typed input and bounded arithmetic

The [strict schema](../src/axiom/schemas/finite-polynomial-assertion-0.1.schema.json)
defines `AXIOM-FINITE-POLYNOMIAL-ASSERTION/0.1` with exactly:

- `format` and ASCII `claim_id`;
- `variables`: 1–8 distinct ASCII names, inclusive rational min/max/positive
  step as in [rational grid 0.1](RATIONAL_ASSERTION_0.1.md); both endpoints
  must align exactly to the grid;
- `assumptions`: 0–16 polynomial constraints (conjunction);
- `conclusion`: one polynomial constraint.

Each constraint has `terms`: an array of 1–16 monomials, `op`: one of
eq/ne/lt/le/gt/ge, and rational `rhs`. Each monomial is
`{"coefficient":{"num":n,"den":d},"powers":{"x":2,"y":1}}`.
Its value is coefficient · x² · y. The `powers` object maps declared
variables to positive JSON integer exponents in 1–4, whose **total degree
per monomial is at most 4**. Empty powers represent a constant.
Duplicate monomials (regardless of order of power keys) and zero coefficients
are rejected rather than silently combined. The polynomial left-hand side is
the exact sum of all listed monomials.

Rational inputs are reduced pairs with actual JSON integer numerator and
positive denominator, magnitude ≤1,000,000,000 for each, and zero represented
only as 0/1. Floats, booleans, unreduced forms, negative denominators, invalid
variable names, negative/fractional/zero exponents, unaligned grids, unknown
members or versions and duplicate JSON members fail closed.

Resource limits: input regular file ≤256 KiB; total Cartesian grid ≤2,000
assignments checked before allocation; all constraints and monomial degree
limits checked before grid allocation. Exact intermediate numerator/denominator
bit lengths are bounded at 4,096 (excess fails with no verdict rather than
rounding). Truncated arithmetic is never used. These are local input/computation
limits, not a hostile-input isolation service or absolute runtime guarantee.
No eval, submitted code, symbolic CAS, optional solver or network is invoked.

## Outcome and replay

`AXIOM-FINITE-POLYNOMIAL-RESULT/0.1` contains exact assertion and schema SHA-256,
backend/version, counts, scoped status and first counterexample. Every
applicable grid point is checked; REJECTED preserves the first violating
point in declared-variable and ascending-grid order, along with exact reduced
rational values for all evaluated assumption and conclusion left sides.
The counts partition the applicable domain. ACCEPTED requires a nonempty
applicable set and no violations; INCONCLUSIVE is the explicit empty
applicable-domain case, not an arithmetic checker deadline.

`formal_assertion_established` is true only for the accepted bounded
assertion. `claim_outcome` remains null; `truth_established`,
`producer_authenticated`, `canonical_promotion_authorized` remain false.
Exit 0 means the check completed and any independently supplied expectation
matched, including REJECTED and INCONCLUSIVE; invalid input, excess resources,
incorrect expectation and mismatching saved report exit 2 with no stdout.
Saved replay requires independently specified expected status and reexecutes
all exact arithmetic before comparing every JSON field. This standalone
polynomial capability supports [portable polynomial CVR export and replay](POLYNOMIAL_RECORD_0.1.md).
Mixed-plan integration still requires a separately reviewed versioned contract.
