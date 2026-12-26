# Portable finite polynomial verification record 0.1

`axiom-polynomial-record run|recheck` uses the existing
[Common Verification Record 0.1](COMMON_VERIFICATION_RECORD_0.1.md) schema
to preserve actual [finite polynomial grid checking](POLYNOMIAL_ASSERTION_0.1.md).
The method is `test`, backend `AXIOM finite polynomial grid enumeration`
version `0.1`; ACCEPTED, REJECTED and INCONCLUSIVE remain scoped to the
explicit finite rational grid, declared polynomial assumptions and conclusion.
It is not a continuous-domain theorem, scientific claim or registry admission.
Existing integer and linear-rational CVRs, mixed plans, schemas and commands
remain unchanged.

The exact assertion JSON SHA-256 binds both CVR statement and subject.
Configuration pins the [polynomial assertion schema](../src/axiom/schemas/finite-polynomial-assertion-0.1.schema.json)
and the [polynomial result schema](../src/axiom/schemas/finite-polynomial-result-0.1.schema.json).
The report is the actual complete `AXIOM-FINITE-POLYNOMIAL-RESULT/0.1`
canonical compact ASCII JSON (sorted keys, no trailing newline), retaining
all exact counts, scoped status and rational witness. The result validator
reuses exact rational witness invariants, with the polynomial-specific strict
schema, count/assumption limits and 4096-bit witness bound. Shape/invariant
validation alone is not verification of the received execution.

## Actual example: archive a nonlinear counterexample

The synthetic rectangle-grid example from [polynomial checking](POLYNOMIAL_ASSERTION_0.1.md)
has 25 declared points and five applicable points under x+y=1. The strict
area bound x·y<1/4 fails at x=y=1/2, where the exact area is 1/4. The record
preserves REJECTED rather than reinterpreting a consistent replay as an
accepted assertion.

```sh
python -m pip install -e .
work=$(mktemp -d)
assertion=examples/polynomial-assertion/rejected.json
input_pin=50c12b0fa0c81942fc110f7fef6fd52425d24d401c3ca5541ad6cae9424adbad
schema_pin=7bc9a67fd283e2960f5514c23ec28e0a3f507b061a9f5963ddbf7c0be29a827a
result_schema_pin=c93a4faa6cc176ece70b45c2ddfc817c9f0c1899897cc5348aa5ec6e3042c7f4

axiom-polynomial-record run "$assertion" --input-sha256 "$input_pin" \
  --schema-sha256 "$schema_pin" --result-schema-sha256 "$result_schema_pin" \
  --claim-id rectangle-grid-area-strict --expect-status REJECTED \
  --output-dir "$work/export"

# Inspect the actual local artifacts before pinning their raw bytes.
python -m json.tool "$work/export/record.json"
python -m json.tool "$work/export/report.json"
record_pin=$(python -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "$work/export/record.json")
report_pin=$(python -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "$work/export/report.json")

axiom-polynomial-record recheck "$assertion" --input-sha256 "$input_pin" \
  --schema-sha256 "$schema_pin" --result-schema-sha256 "$result_schema_pin" \
  --claim-id rectangle-grid-area-strict --expect-status REJECTED \
  --record "$work/export/record.json" --record-sha256 "$record_pin" \
  --report "$work/export/report.json" --report-sha256 "$report_pin"
```

Successful replay returns `consistent: true`, `assertion_recomputed: true`,
`recorded_status: REJECTED` and both external digest checks true. The
accepted and inconclusive fixtures can also be exported and replayed using
their own reviewed assertion pins, claim IDs, and expected status.
No optional solver, GPU, external model or network dependency is required.
The rectangle fixtures are synthetic bounded mathematics, not measured data
or a general optimization theorem.

## Independent replay and limits

Keep original assertion bytes, both schema versions, complete CVR and original
canonical report together. For received evidence, use independently reviewed
expected raw digests, claim identity and outcome; a hash calculated solely
from the received package is not independent evidence. If the CVR declares
a producer commit, pass the independently reviewed full 40-character value
through `--source-commit` during replay. `--claim-kind` defaults to
`axiom_claim`; a consumer may use `library_entity` only with independent
review of the existing claim correspondence. No registry admission is implied.

Replay checks exact external raw record/report pins, validates the CVR schema,
reruns actual bounded nonlinear enumeration under the reviewed assertion,
schema, identity and expected status, validates the recomputed result
against the pinned result schema, and requires the complete canonical report
bytes to equal the archived report. AXIOM reconstructs every CVR field,
including record ID, validates chronological historical timestamps, and checks
raw record byte equality. A coordinated rehash of a forged witness, count,
report and record still fails exact recomputation. Chronological timestamp
consistency is not proof of actual historical execution time; a revision
string or matching digests do not authenticate the producer.

All checker resource bounds remain: 256 KiB assertion; up to 8 variables,
16 assumptions, 16 monomials per constraint, total degree 4, 2,000 grid
assignments and 4096-bit normalized exact arithmetic intermediates.
Exported witness numerators and denominators must also stay within 4096 bits.
Record/report readers are bounded at 16 MiB. No executable submitted code,
unbounded quantification, binary floats or external evaluator. This is a
controlled local workflow, not an untrusted-input security isolation
service or absolute runtime guarantee.

Exit 0 means the explicitly expected scoped check succeeded (including
REJECTED/INCONCLUSIVE), exit 2 with empty stdout indicates failure. Export
writes to a new directory only and never overwrites existing output; an I/O
failure can leave incomplete output, not a valid archive to ingest.
The CVR method is not a general proof certificate. Scientific interpretation,
producer authentication and canonical admission remain unestablished.
[Plan 0.5](CHECK_PLAN_0.5.md) also supports portable polynomial archive replay; this does not promote a plan report to a scientific verification record.
