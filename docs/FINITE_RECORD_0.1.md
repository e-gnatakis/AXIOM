# Portable finite assertion verification record 0.1

`axiom-finite-record` exports a complete execution of the bounded
[finite integer assertion checker](FINITE_ASSERTION_0.1.md) using the existing
[Common Verification Record 0.1](COMMON_VERIFICATION_RECORD_0.1.md) schema.
No schema version change or automatic claim-outcome mapping is introduced.
The [0.3 mixed plan](CHECK_PLAN_0.3.md) also supports this archive replay under independently pinned inputs.
The record can preserve ACCEPTED, REJECTED or INCONCLUSIVE. Its method is
`test`, with backend `AXIOM finite integer enumeration` version `0.1`:
it exhaustively tests each assignment in the exact finite declared domain,
not an unbounded theorem or a scientific claim.

The complete report is the actual
[finite local-check 0.2 envelope](CHECK_PLAN_0.2.md), encoded in compact
canonical ASCII JSON with sorted object keys, no trailing newline. This
retains the input/schema digests, exact counts, witness when rejected,
all scoped flags and backend identity. CVR stores the SHA-256 of those
**exact** report bytes. CVR statement and subject digests are both the
raw assertion JSON SHA-256, with media type application/json. CVR
configuration binds both the finite assertion IR schema and the finite
local-check result schema. Logical artifact paths are descriptive, not
paths to fetch or execute.

## Actual example: archive a counterexample and replay it

The rejected fixture concerns integers x in [−2,2] and y in [−1,1].
Under x+y ≥ 0 the proposed conclusion 2x+2y > 0 is false for three of nine
applicable assignments. The deterministic first witness x=−1, y=1 gives
zero on both left-hand sides. The CVR preserves REJECTED, even though its
subsequent replay is consistent.

Run from the root of a controlled local checkout:

```sh
python -m pip install -e .
work=$(mktemp -d)
assertion=examples/finite-assertion/rejected.json
input_pin=37a70604070857aa110e83bf8a3792d35538502f3df9df55fc656d210f0befb7
schema_pin=1af292a1c72d4835797201d6a86a4013ac63edf5ff5125ab8e6de82ab5117129
envelope_schema_pin=d2c436ddee217e8c88cf79bfaca217e9e7523b626f2fb84be21a44cd4af988fd

axiom-finite-record run "$assertion" --input-sha256 "$input_pin" \
  --schema-sha256 "$schema_pin" --envelope-schema-sha256 "$envelope_schema_pin" \
  --claim-id integer-double-positive --expect-status REJECTED \
  --output-dir "$work/export"

# Inspect the actual local artifacts. These pins are for your own reviewed output.
python -m json.tool "$work/export/record.json"
python -m json.tool "$work/export/report.json"
record_pin=$(python -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "$work/export/record.json")
report_pin=$(python -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "$work/export/report.json")

axiom-finite-record recheck "$assertion" --input-sha256 "$input_pin" \
  --schema-sha256 "$schema_pin" --envelope-schema-sha256 "$envelope_schema_pin" \
  --claim-id integer-double-positive --expect-status REJECTED \
  --record "$work/export/record.json" --record-sha256 "$record_pin" \
  --report "$work/export/report.json" --report-sha256 "$report_pin"
```

Exit 0 for recheck means `consistent: true`, `assertion_recomputed: true`,
`recorded_status: REJECTED` and both external record/report digest checks true.
It does not mean the assertion was accepted. In another run use either
the accepted or inconclusive fixtures and their own reviewed claim IDs,
assertion pins, and expected statuses. All checks use exact local arithmetic;
no network or optional solver is needed.

Keep the assertion, reviewed schema versions, complete record and report
together. The exporter writes only a new output directory; an existing
directory is never replaced. A failed I/O operation may leave incomplete
output; do not ingest it as a valid archive.

## Independent evidence requirements

When replaying received evidence, use independently reviewed input, schema,
envelope schema, record and report digests and the expected claim ID, reference
kind and outcome from a trusted source; do not calculate them solely from the
received files and call them independent. For a known producer revision, pass
`--source-commit` with that exact 40-character commit for both run and replay;
if declared in the record, omission or a different value prevents reconstruction.
This declaration is not producer authentication. `--claim-kind` defaults to
`axiom_claim`; a consumer may use `library_entity` only after independently
reviewing that existing claim identity. A portable CVR is not canonical admission.

Replay first verifies the independent raw record/report pins, validates the CVR
schema, then actually reexecutes the finite checker under the independent
input/schema/identity/status constraints. The entire canonical envelope must
equal the saved report bytes. AXIOM reconstructs every CVR field, including ID,
and requires byte equality with the archived canonical record. Historical
timestamp fields must be chronologically consistent and created_at must equal
completion; their actual historical values are not authenticated. Changing a
counterexample or result and recomputing the record/report hashes still fails
against actual finite execution. Changing record fields and recomputing the
ID still fails reconstruction. A mismatch fails closed with exit 2 and empty
stdout.

The checker establishes only the formal finite outcome. Claim-to-assertion
translation, provenance, source identity, historical time and interpretation
require separate review. Backend `ACCEPTED` and a consistent replay do not
establish a scientific claim or canonical admission. No integration with any
external evidence registry is implied by this transport format.
