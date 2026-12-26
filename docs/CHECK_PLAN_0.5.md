# Local verification plan 0.5: portable polynomial CVR replay

The 0.5 plan extends [plan 0.4](CHECK_PLAN_0.4.md) with one explicit method:
`replay-polynomial-record`. It reexecutes a
[portable bounded polynomial CVR](POLYNOMIAL_RECORD_0.1.md) using the existing
actual nonlinear rechecker. Replay consistency retains the recorded outcome,
not a new claim-level verdict or general theorem.

## Actual mixed example

Run from the root of a controlled local checkout:

```sh
python -m pip install -e .
work=$(mktemp -d)
axiom-plan examples/check-plan/polynomial-record-plan-v05.json --root examples \
  --plan-sha256 1dfa133904e4ff6292703e13bf3d21339d57bf60861239bd65bbf796e0e59f5f \
  > "$work/plan-result.json"
axiom-plan examples/check-plan/polynomial-record-plan-v05.json --root examples \
  --plan-sha256 1dfa133904e4ff6292703e13bf3d21339d57bf60861239bd65bbf796e0e59f5f \
  --compare-report "$work/plan-result.json"
```

The example keeps the existing eight-step bound. All artifacts are synthetic
byte/arithmetic examples rather than empirical scientific findings. The
ordered steps actually run:

1. `bundle`: VALIDATED bundle integrity.
2. `comparison`: CONSISTENT exact pairs archive, recorded REJECTED.
3. `archive-rejected`: CONSISTENT integer CVR, recorded REJECTED.
4. `rational-accepted`: CONSISTENT rational CVR, recorded ACCEPTED.
5. `rational-inconclusive`: CONSISTENT rational CVR, recorded INCONCLUSIVE.
6. `polynomial-accepted`: CONSISTENT polynomial CVR, recorded ACCEPTED.
7. `polynomial-rejected`: CONSISTENT polynomial CVR, recorded REJECTED.
8. `polynomial-inconclusive`: CONSISTENT polynomial CVR, recorded INCONCLUSIVE.

The new [polynomial archives](../examples/check-plan/polynomial-cvr/) were
actually exported with merged AXIOM revision
`aa175733584eb095d44cf354085ca3a494f4b5c7`, preserving the exact finite
rectangle-grid results. The rejected archive has x=y=1/2 and area 1/4 as
its first counterexample; inconclusive has zero applicable assignments.
The [original assertions](../examples/polynomial-assertion/) and exact record
and report digests are bound by the reviewed example plan. The revision
and historical timestamps do not authenticate the producer.

## Version and method contract

The [0.5 plan schema](../src/axiom/schemas/check-plan-0.5.schema.json)
keeps the previous versions' methods and 1–8 ordered unique steps.
The new step has:

- `id`, `method: "replay-polynomial-record"`;
- `artifact`, `record`, `report`: exact relative local path and raw SHA-256;
- `schema_sha256`, `result_schema_sha256`: the two reviewed polynomial schemas;
- `claim_id`, `claim_kind`, `expected_status` (ACCEPTED, REJECTED, INCONCLUSIVE);
- optional `source_commit`: independently expected full declared commit,
  required when declared in the CVR.

The direct equivalent is `axiom-check replay-polynomial-record ASSERTION
--input-sha256 ... --schema-sha256 ... --result-schema-sha256 ...
--claim-id ... --claim-kind ... --expect-status ...
--record RECORD --record-sha256 ... --report REPORT --report-sha256 ...
[--source-commit COMMIT] [--compare-envelope SAVED]`.
Supply pins and expectations from independently reviewed evidence; computing
them solely from an untrusted received package does not establish independence.

New plan reports are `AXIOM-CHECK-PLAN-RESULT/0.5`. The finite polynomial
archive replay uses the strict [local replay schema 0.5](../src/axiom/schemas/local-check-0.5.schema.json).
Outer CONSISTENT is separate from nested `recorded_status`. Nested results
retain actual assertion recomputation, the five independently reviewed pins,
claim identity, declared-source field check and scope flags. The original
pinned CVR/report retain exact monomials, counts and rational witness; the
compact consistency envelope does not replace them. Shape and cross-field
checks are not independent reexecution. The actual polynomial rechecker
reruns bounded arithmetic and reconstructs every archive byte.

Previous 0.1–0.4 plan formats, schemas and result semantics remain unchanged
and reject the new method. Old steps keep their prior envelope formats in a
0.5 plan. A consumer must recognize the precise version.

Rehashing any forged integer, rational or polynomial CVR/report and a newly
pinned plan still fails actual reconstruction for that assertion. Wrong claim,
status, source, schema and raw artifact pins, obsolete plan version, a ninth
step and inconsistent saved reports fail with exit 2 and empty stdout.
Existing path, file-size and bounded grid/monomial arithmetic limits apply.
No arbitrary execution, dependency graph, generated step inputs, public
service, authentication, claim-level truth or canonical Library admission
is implied.
