# Local verification plan 0.3: portable finite CVR replay

For the compatible extension that replays a portable rational CVR, see [plan 0.4](CHECK_PLAN_0.4.md). The 0.3 contract remains unchanged.

The 0.3 plan extends [plan 0.2](CHECK_PLAN_0.2.md) with one explicit method:
`replay-finite-record`. It reruns an archived
[portable finite CVR](FINITE_RECORD_0.1.md) using the existing finite
rechecker, not merely checking its reported digest. It does not merge or
adjudicate scientific claims.

## Actual mixed example

Run from the root of a controlled local checkout:

```sh
python -m pip install -e .
work=$(mktemp -d)
axiom-plan examples/check-plan/finite-record-plan-v03.json --root examples \
  --plan-sha256 5c72e0a8d421c67de3b40b0bc94ceeed87485b90e0c1a5150571c329a77b5872 \
  > "$work/plan-result.json"
axiom-plan examples/check-plan/finite-record-plan-v03.json --root examples \
  --plan-sha256 5c72e0a8d421c67de3b40b0bc94ceeed87485b90e0c1a5150571c329a77b5872 \
  --compare-report "$work/plan-result.json"
```

The example performs six actual local checks with no optional solver.
All evidence is deliberately synthetic mathematical or byte fixtures, not a
scientific experiment or general theorem. The plan includes the previously
documented bundle integrity and exact comparison; a fresh finite assertion
accepted on 9/9 applicable assignments; and three archived finite CVRs with
recorded ACCEPTED, REJECTED and INCONCLUSIVE. The rechecks return CONSISTENT
only because complete finite enumeration and CVR reconstruction agree with
each archive under the reviewed pins. The REJECTED archive retains its
counterexample x=-1, y=1, and INCONCLUSIVE retains its empty applicable domain.
No claim is promoted by the plan's `ALL_EXPECTATIONS_MET` result.

The three archived records and canonical reports were actually exported from
the finite-record CLI of AXIOM merged revision
`776a94f6e119a48ecef44ca7b8fa853251359c0f`. They are preserved under
[finite-cvr](../examples/check-plan/finite-cvr/), with exact raw digests
specified independently in the locally reviewed example plan. The
assertion inputs are [here](../examples/finite-assertion/). This producer
revision declaration is not authenticated. Historical times are not proven.

## Method and compatibility

The [0.3 plan schema](../src/axiom/schemas/check-plan-0.3.schema.json) retains
all 0.1 and 0.2 steps, ordered with distinct IDs (1–8). A new step contains:

- `id`, `method: "replay-finite-record"`;
- `artifact`, `record`, `report`: each exact relative local path and raw SHA-256;
- `schema_sha256`, `envelope_schema_sha256`: the two reviewed finite schemas;
- `claim_id`, `claim_kind`, `expected_status` (ACCEPTED, REJECTED, INCONCLUSIVE);
- optional `source_commit`: independently expected full declared commit, required
  when declared in the CVR.

The direct equivalent is `axiom-check replay-finite-record ASSERTION
--input-sha256 ... --schema-sha256 ... --envelope-schema-sha256 ...
--claim-id ... --claim-kind ... --expect-status ...
--record RECORD --record-sha256 ... --report REPORT --report-sha256 ...
[--source-commit COMMIT] [--compare-envelope SAVED]`. It reuses the actual
finite CVR replay routine; it requires all expected hashes and status. Use
the exact values and artifact paths from a separately reviewed plan, not
from an untrusted received report. A pinned plan is not independent
evidence unless independently reviewed.

New plan reports have format `AXIOM-CHECK-PLAN-RESULT/0.3`. New method
envelopes use the strict
[finite replay schema 0.3](../src/axiom/schemas/local-check-0.3.schema.json)
and outer `CONSISTENT` status. Nested `recorded_status` preserves ACCEPTED,
REJECTED or INCONCLUSIVE, `assertion_recomputed: true`, all five independently
pinned digests and the checked claim identity and declared-source field.
To inspect exact counts/witness, review the separately pinned report;
the replay envelope is a compact consistency record rather than a replacement
for the original CVR/report pair. Cross-field validators prevent fabricated
pin mismatches and invalid flags; they alone cannot authenticate or verify an
execution. Actual replay is required.

Older 0.1 and 0.2 plans and their outputs retain the exact prior formats and
methods. They reject this new method. Even in a 0.3 plan, old step envelopes
keep their original formats. A consumer must recognize the precise version.

A coordinated tamper of the report and CVR (including regenerated hashes and
new plan digest) still fails actual finite reconstruction. Wrong artifact,
schema, claim, status or declared producer pins fail closed with exit 2 and
empty stdout, as does a mismatching saved plan/envelope. Existing bounded local
path and artifact conditions apply. No dependency graph, generated step
inputs, untrusted execution, public service, claim-level truth, authentication
or canonical Library admission is implied.
