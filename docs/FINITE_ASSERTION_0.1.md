# Finite integer assertion 0.1

This is AXIOM's first **typed claim-semantics subset**, rather than a free-text
claim or an expected-status declaration. It represents the precise assertion:

> For every integer assignment in the declared finite domains, if every
> assumption holds, the conclusion holds.

It uses exact Python integer arithmetic and visits every assignment, including
all counterexamples, within a hard limit of 10,000 assignments. It requires no
Z3, Lean, AI evaluator, network or executable submitted code. A conclusion
accepted here is a fact about the exact finite formal assertion **only**;
it neither expands the domain nor establishes an informal or scientific claim.
The statement-to-assertion mapping and assumptions still require independent review.

## Actual example

The fixtures concern two integers, x from −2 to 2 and y from −1 to 1.
The assumption is x+y ≥ 0. Compare two conclusions:

- 2x+2y ≥ 0: all 9 applicable assignments satisfy it (15 in the stated domain).
- 2x+2y > 0: only 6 of those 9 satisfy it. The first counterexample is
  x=−1, y=1: the assumption is true and the conclusion is false.

A third fixture replaces the assumption with x+y ≥ 20. No assignment
satisfies this assumption, so AXIOM reports `INCONCLUSIVE`, intentionally
not a vacuously accepted result.

```sh
python -m pip install -e .
work=$(mktemp -d)
axiom-finite-check examples/finite-assertion/accepted.json \
  --input-sha256 d61202d4f4b768893d75e570a1686221a9270ca2100a120acb48f831735ba1a4 \
  --expect-status ACCEPTED
axiom-finite-check examples/finite-assertion/rejected.json \
  --input-sha256 37a70604070857aa110e83bf8a3792d35538502f3df9df55fc656d210f0befb7 \
  --expect-status REJECTED > "$work/saved.json"
axiom-finite-check examples/finite-assertion/rejected.json \
  --input-sha256 37a70604070857aa110e83bf8a3792d35538502f3df9df55fc656d210f0befb7 \
  --expect-status REJECTED --compare-report "$work/saved.json"
axiom-finite-check examples/finite-assertion/inconclusive.json \
  --input-sha256 83ec10d074030171e93a821237e68303b1115b93d6ad4ca84139696782ea96c5 \
  --expect-status INCONCLUSIVE
```

The example pins are shown for reproducibility. When checking a received
assertion, obtain the expected digest from separately reviewed source bytes;
never treat a digest computed from an unreviewed submitted artifact as independent
evidence. The saved-report command recomputes all results, including the actual
counterexample, and compares all fields. A report alone is not evidence that
an execution really occurred.

## Input IR

The [JSON schema](../src/axiom/schemas/finite-assertion-0.1.schema.json) defines
`AXIOM-FINITE-ASSERTION/0.1`, with exactly:

- `format` and ASCII `claim_id`;
- `variables`: 1–8 distinct ASCII variable names and inclusive integer
  `min`/`max` bounds;
- `assumptions`: 0–32 constraints, interpreted conjunctively (empty means true);
- `conclusion`: one constraint, evaluated only on applicable assignments.

Each constraint has a nonempty `terms` object mapping declared variables to
nonzero integer coefficients; `op` is one of `eq`, `ne`, `lt`, `le`, `gt`,
`ge`; `rhs` is an integer. The left-hand side is the exact sum of each
coefficient times its variable value. All literal integers are limited to
±1,000,000,000; floats, booleans, unknown members, duplicate JSON members,
invalid or duplicate variable names, undeclared variables, backwards bounds,
and domains whose Cartesian product exceeds 10,000 assignments are rejected.
Raw inputs must be regular files at most 256 KiB. No code, nonlinear terms,
rational literals, unbounded quantifiers, external data or inference of
assumptions from natural language are permitted.

## Output and limits

`AXIOM-FINITE-RESULT/0.1` binds the exact assertion and schema SHA-256, claim ID,
backend/producer versions, status and counts. `domain` is the full Cartesian
product, `applicable` counts all assumption-satisfying assignments, and
`satisfying` + `violating` equals `applicable`. REJECTED includes the first
counterexample in deterministic declared-variable and ascending-domain order,
with the assignment and all evaluated assumption and conclusion left sides.

`formal_assertion_established` is true only on an exhaustive ACCEPTED result.
`claim_outcome` remains null; `truth_established`, `producer_authenticated`
and `canonical_promotion_authorized` remain false. INCONCLUSIVE here means
the assumption domain is empty, not an arithmetic checker timeout. A completed
check without status expectation exits 0 irrespective of backend outcome.
If a caller supplies an expectation, disagreement fails closed with exit 2
and empty stdout, as do malformed inputs and mismatching replay. Saved replay
requires an independently specified expected status.

This checker does not claim general theorem proving, unrestricted logic,
cryptographically authenticated provenance, or hostile-input service isolation.
The direct IR remains available; [local check and plan 0.2](CHECK_PLAN_0.2.md)
also integrate finite verification under reviewed input and schema pins. [Portable finite CVR export and replay](FINITE_RECORD_0.1.md)
are supported; Library ingestion still requires separately reviewed admission rules. Future broader
claim semantics require typed additional predicates/quantifiers, exact translation
review and independent positive/negative/counterexample verification.
