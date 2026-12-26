# Exact rational affine implication with explicit premises

For example, suppose x≥1/3 and y≥−1/2. Then (3/2)x+(2/3)y≥0. AXIOM can independently check an explicit proof: multiply x−1/3≥0 by 3/2, multiply y+1/2≥0 by 2/3, and add nonnegative slack 1/6. The result is exactly the claimed affine inequality. The point (1/3,−1/2) is a separately checked feasible rational witness; both premise values are zero, and the conclusion value is 1/6.

## Supported statement and evidence

`AXIOM-LINEAR-IMPLICATION/0.1` declares one to eight distinct variables, one to sixteen premises and one conclusion, each represented **only** by the literal relation `ge_zero`: constant plus a full map of coefficients of the declared variables ≥0. All numbers are reduced exact rational literals (integer numerator magnitude ≤10⁹, positive denominator ≤10⁹). The domain is rational assignments satisfying every premise. No strict inequalities, inferred inequality direction, nonlinear expressions, probabilities, unit conversion or arbitrary natural-language translation.

A separately pinned `AXIOM-LINEAR-IMPLICATION-EVIDENCE/0.1` binds the exact assertion SHA-256 and one of two explicit evidence kinds:

- **nonnegative_combination**: a rational weight for every premise, nonnegative constant slack, and a complete rational assignment. Verify every weight/slack ≥0; exactly combine each constant and every variable coefficient. If this matches the conclusion coefficient-by-coefficient and direct evaluation of the assignment satisfies every premise, the implication is **ACCEPTED** on the nonempty rational feasible domain. This is a sufficient algebraic proof, not sampling. Although the same algebraic inequality is sound over real points satisfying the premises, this profile asserts rational-domain semantics and supplies only a rational witness.
- **counterexample**: a complete rational assignment, evaluated directly on every premise and conclusion. If all premises ≥0 but the conclusion <0, the original implication is **REJECTED** with an actual feasible counterexample.

Absent evidence, incompatible weight count, negative weights/slack, failed coefficient identity, infeasible witness or a witness not violating the goal returns **INCONCLUSIVE**. Contradictory premises cannot yield a valid feasible witness: even a syntactically valid algebraic combination does not get vacuous acceptance. This does not decide infeasibility or search for multipliers/counterexamples; no solver completeness claim. Wrong bindings, malformed schema, unsupported relation, unreduced rational or missing required evidence fields are hard errors, not refutations.

Inputs and schemas are each ≤64 KiB, bounded exact rational arithmetic uses the existing 65,536 operation/4096-bit reduced numerator/denominator limits, report ≤512 KiB. No partial proof/witness is emitted on resource exhaustion. This local controlled checker does not authenticate producers, validate scientific interpretations, authorize canonical admission, or operate as a multi-tenant service.

## Reproduce actual positive and negative examples

Install `python -m pip install -e .`. Keep independently reviewed source, evidence and both schema pins.

```sh
axiom-linear-implication examples/linear-implication/rational-weights.json \
  --input-sha256 43626798211b62eae13b19523ac65836fa1cf609042e8560f11288f7e5329bd6 \
  --schema-sha256 3957250c96adc752941255a0e8ae24760c99d4ef5ddb00c94f47f87b4b6cde02 \
  --evidence examples/linear-implication/rational-weights.evidence.json \
  --evidence-sha256 6a34b262d6897629942641d11536348df0faf9afe8c0f1091388162d560a8f6d \
  --evidence-schema-sha256 219a2328a59416285f4fc525326fcc2b21ff6b0d6cde0cf482d38500c8c845f4 \
  --expect-status ACCEPTED > report.json
```

Actual report SHA-256 `185f3889ebe85b9c9d9cf9d502c3f8084123280d483bb4084d44b59c25395f50`. Add `--compare-report report.json --report-sha256 185f3889ebe85b9c9d9cf9d502c3f8084123280d483bb4084d44b59c25395f50` to recheck exact bytes against a separately reviewed report.

The actual counterexample x=0 refutes x≥0 ⇒ x−1≥0; assertion SHA `bfb7e9b8b364aeba9fdfa3b437fefbde7defd492146d6d4c22cd1eb08ccb7039`, evidence SHA `4c0e5d6b2458263112bca9704cd81b6173dd08e2faa378ea7015434b7cb1a9f6`, report SHA `476079e91c580b400c33981fa66e0c02310ed93176b8c43e0b80542e22d98e34`. Other fixtures include contradictory premises, negative multiplier, incorrect combination, infeasible alleged counterexample, and no evidence, all inconclusive.

Exit 0 means the explicitly expected scoped result and optional report bytes matched. An inconclusive or rejected result is not proof of the original implication. Pin mismatch, malformed input or unmet expected result exits 2 without a success report.
