# Local verification plan 0.2: finite assertion integration

For the compatible extension that replays a portable finite CVR, see [plan 0.3](CHECK_PLAN_0.3.md). The 0.2 contract remains unchanged.

A 0.2 plan retains the three [0.1 check methods](CHECK_PLAN_0.1.md) and
adds an explicit fourth method, `check-finite`, for the
[finite integer assertion IR](FINITE_ASSERTION_0.1.md). This is an actual
bounded local enumeration, not a claim-level assertion about arbitrary
mathematics or science.

## Real five-step mixed example

Run the installed AXIOM commands from the repository root:

```sh
python -m pip install -e .
work=$(mktemp -d)
axiom-plan examples/check-plan/finite-plan-v02.json --root examples \
  --plan-sha256 9da8b929ff530e4f953ca59cd092dc5b4e7f2b0a10b9c3759ad674f757707b07 \
  > "$work/plan-result.json"
axiom-plan examples/check-plan/finite-plan-v02.json --root examples \
  --plan-sha256 9da8b929ff530e4f953ca59cd092dc5b4e7f2b0a10b9c3759ad674f757707b07 \
  --compare-report "$work/plan-result.json"
```

This example uses only previously documented synthetic fixtures, no optional
solver dependency and no external model. Each step is actually checked:
bundle integrity VALIDATED; archived exact comparison replay CONSISTENT
with recorded REJECTED outcome; bounded finite assertion ACCEPTED (9/9
applicable); finite assertion REJECTED (3 violations, witness x=-1, y=1);
and finite assertion INCONCLUSIVE (no applicable assignments). A matching
overall `ALL_EXPECTATIONS_MET` result does not imply only accepted
claims, vacuous truth, or any scientific adjudication.

Direct router equivalent for the finite rejection:

```sh
axiom-check check-finite examples/finite-assertion/rejected.json \
  --input-sha256 37a70604070857aa110e83bf8a3792d35538502f3df9df55fc656d210f0befb7 \
  --schema-sha256 1af292a1c72d4835797201d6a86a4013ac63edf5ff5125ab8e6de82ab5117129 \
  --claim-id integer-double-positive --expect-status REJECTED \
  > "$work/finite-envelope.json"
axiom-check check-finite examples/finite-assertion/rejected.json \
  --input-sha256 37a70604070857aa110e83bf8a3792d35538502f3df9df55fc656d210f0befb7 \
  --schema-sha256 1af292a1c72d4835797201d6a86a4013ac63edf5ff5125ab8e6de82ab5117129 \
  --claim-id integer-double-positive --expect-status REJECTED \
  --compare-envelope "$work/finite-envelope.json"
```

Review each formal assertion, the meaning of its finite domain and assumptions,
the exact schema, input and expected claim identity/status independently. The
example pins are published for reproducibility; do not copy received digests
from an untrusted report and call that independent evidence.

## Version and input contract

- `AXIOM-CHECK-PLAN/0.1` and its result format and three methods remain
  unchanged; a finite method is rejected in a 0.1 plan.
- `AXIOM-CHECK-PLAN/0.2` uses the
  [0.2 plan schema](../src/axiom/schemas/check-plan-0.2.schema.json).
  It retains 1–8 ordered steps with unique IDs. One explicit finite step has
  exactly six fields: `id`, `method: "check-finite"`, `artifact`
  (relative path and raw SHA-256), `schema_sha256`, `claim_id`, and
  `expected_status` (ACCEPTED, REJECTED or INCONCLUSIVE).
- The trusted finite assertion schema bytes are pinned separately from the
  assertion. Both hashes are preflighted and checked again during execution.
  Actual output claim ID and status must equal the reviewed expectations.
  Existing 0.1 path, input-size, method and replay contracts still apply.
- The 0.2 plan emits `AXIOM-CHECK-PLAN-RESULT/0.2`. Old methods retain
  their exact `AXIOM-LOCAL-CHECK/0.1` envelope; finite steps use
  `AXIOM-LOCAL-CHECK/0.2`, whose
  [strict schema](../src/axiom/schemas/local-check-0.2.schema.json)
  is intentionally finite-specific. An old consumer should reject unfamiliar
  versions rather than assume 0.2 means 0.1.

The finite envelope retains the complete `AXIOM-FINITE-RESULT/0.1`
inside its `result`, including counts, counterexample, statement and schema
digests, scoped status and limitations. The outer envelope's status, producer
version and provenance pins must match the inner result; count arithmetic
and status/witness invariants are checked. Shape checks alone cannot
authenticate an execution or verify a received witness. Saved replay requires
actual enumeration against independently pinned input, schema, claim and
status, and equality of every field. Both kinds of replay exit 2 with
empty stdout on mismatch.

No changes to Common Verification Record 0.1 or Library admission rules.
[Finite portable CVR export and replay](FINITE_RECORD_0.1.md) is supported for
one finite result at a time; a plan report is not itself a CVR. Scientific
claim interpretation and registry admission remain independent. No arbitrary code or network execution, no solver
selection or hidden agent reasoning, no general proof or scientific truth
claim. Controlled local artifact roots only.
