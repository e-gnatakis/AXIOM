# Local verification plan 0.4: portable rational CVR replay

For the compatible extension that replays a portable polynomial CVR, see [plan 0.5](CHECK_PLAN_0.5.md). The 0.4 contract remains unchanged.

The 0.4 plan extends [plan 0.3](CHECK_PLAN_0.3.md) with one explicit method:
`replay-rational-record`. It reexecutes a
[portable rational grid CVR](RATIONAL_RECORD_0.1.md) using the existing
rational rechecker, preserving the exact rational result and archived outcome.
This is not a continuous-domain theorem, a claim adjudicator or scientific
registry approval.

## Actual mixed example

Run from the root of a controlled local checkout:

```sh
python -m pip install -e .
work=$(mktemp -d)
axiom-plan examples/check-plan/rational-record-plan-v04.json --root examples \
  --plan-sha256 d5e113a25c5d28a52089c0a1facd80033de8badf2b3e0db8c0d014742027c023 \
  > "$work/plan-result.json"
axiom-plan examples/check-plan/rational-record-plan-v04.json --root examples \
  --plan-sha256 d5e113a25c5d28a52089c0a1facd80033de8badf2b3e0db8c0d014742027c023 \
  --compare-report "$work/plan-result.json"
```

Eight actual local checks use explicit synthetic byte and arithmetic
fixtures (not empirical data): bundle VALIDATED, prior exact comparison
CONSISTENT/recorded REJECTED, three archived finite integer CVRs
CONSISTENT/recorded ACCEPTED, REJECTED, INCONCLUSIVE, and three archived
finite rational-grid CVRs CONSISTENT/recorded ACCEPTED, REJECTED,
INCONCLUSIVE. The rational rejection preserves its exact first witness
x=1/10, y=3/10, conclusion LHS 1/5; the inconclusive assertion has no
applicable assignment. The new method is only a trustworthy **replay
consistency** result within independently pinned reviewed artifacts; the outer
`ALL_EXPECTATIONS_MET` report does not mean all assertions were accepted.

The small [rational archive fixtures](../examples/check-plan/rational-cvr/)
were actually exported by merged AXIOM source
`3c27b6540ccd9dc2669369e99b1dd53ff4d78f56` using the portable rational CVR
command. The [existing integer archives](../examples/check-plan/finite-cvr/)
are unchanged. The source-revision declaration is not producer or time
authentication. The input assertions are under
[examples/rational-assertion](../examples/rational-assertion/).

## Versioned method contract

The [0.4 plan schema](../src/axiom/schemas/check-plan-0.4.schema.json)
keeps the previous versions' methods and 1–8 ordered unique steps.
A new rational replay step contains:

- `id`, `method: "replay-rational-record"`;
- `artifact`, `record`, `report`: exact relative local path and raw SHA-256;
- `schema_sha256`, `result_schema_sha256`: the two reviewed rational schemas;
- `claim_id`, `claim_kind`, `expected_status` (ACCEPTED, REJECTED, INCONCLUSIVE);
- optional `source_commit`: independently expected full declared commit,
  required when declared in the CVR.

The direct equivalent is `axiom-check replay-rational-record ASSERTION
--input-sha256 ... --schema-sha256 ... --result-schema-sha256 ...
--claim-id ... --claim-kind ... --expect-status ...
--record RECORD --record-sha256 ... --report REPORT --report-sha256 ...
[--source-commit COMMIT] [--compare-envelope SAVED]`.
Supply the explicit claims and raw pins from independently reviewed evidence,
not an untrusted received report. A pin calculated only from the received
package does not establish independence.

New plan reports are `AXIOM-CHECK-PLAN-RESULT/0.4`, new method results
use the strict [local replay schema 0.4](../src/axiom/schemas/local-check-0.4.schema.json).
The outer envelope status CONSISTENT is separate from nested
`recorded_status`. Nested results retain assertion reexecution and the five
pins, independent claim identity, source-revision field check and scope flags.
Complete exact rational witnesses and counts remain in the original pinned
CVR/report, not duplicated in the compact replay envelope. Shape and
cross-field validation alone cannot establish that an execution occurred:
actual reexecution and complete canonical CVR reconstruction are required.

Previous 0.1, 0.2 and 0.3 plans and envelope formats remain unchanged and
reject the new method. Old steps in a 0.4 plan retain their prior envelope
versions. A consumer must recognize the precise version.

Rehashing a forged witness/CVR/report and a newly pinned plan still fails
actual reconstruction for both integer and rational archived assertions.
Wrong source, claim, status, schema or artifact pins, obsolete plan version,
a ninth step and inconsistent saved reports fail with exit 2 and empty stdout.
Existing path, finite grid and artifact size limits apply. No dependency
graph, generated-step inputs, arbitrary execution, public service, claim-level
truth, authentication or canonical Library admission is implied.
