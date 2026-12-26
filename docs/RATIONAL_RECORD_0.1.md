# Portable finite rational verification record 0.1

`axiom-rational-record run|recheck` uses the existing
[Common Verification Record 0.1](COMMON_VERIFICATION_RECORD_0.1.md)
schema to preserve an actual [finite rational grid assertion](RATIONAL_ASSERTION_0.1.md)
execution. The record method is `test`, backend
`AXIOM finite rational grid enumeration` version `0.1`. Its status is
ACCEPTED, REJECTED or INCONCLUSIVE. It describes only the explicit finite
grid, not an unrestricted rational interval, mathematical theorem or empirical
claim. Existing finite integer records, local-check and plan contracts remain
unchanged.

The exact assertion JSON SHA-256 binds both CVR statement and subject.
Configuration pins the [rational assertion schema](../src/axiom/schemas/finite-rational-assertion-0.1.schema.json)
and the [rational result schema](../src/axiom/schemas/finite-rational-result-0.1.schema.json).
The report is the actual complete `AXIOM-FINITE-RATIONAL-RESULT/0.1` from
exact enumeration, encoded compact sorted ASCII JSON with no trailing newline.
Its raw digest binds all counts, status, complete rational witness and all
scope flags. The result validator checks shape, count/status invariants and
exact reduced witness rationals; shape validation is not authentication or
independent reexecution.

## Actual example: archive an exact rational counterexample

The synthetic weighted-average fixture from [rational checking](RATIONAL_ASSERTION_0.1.md)
has four declared grid points, three applicable points under x+y ≤ 2/5, and
two violations of the strict conclusion x/2+y/2 < 1/5. Its first exact witness
is x=1/10, y=3/10; the assumption LHS is 2/5 and conclusion LHS is 1/5.
Run from the root of a controlled local checkout:

```sh
python -m pip install -e .
work=$(mktemp -d)
assertion=examples/rational-assertion/rejected.json
input_pin=9ca2768e17be847bb12b9834a70e5a7d0bd5bbbf4a7b14f58d81d5d8e2ee36a1
schema_pin=7af8427855059ffa150dd057cf32e2198d0b5e9b6d8dcd29dccee7504c756e73
result_schema_pin=c81f62a31650779e2431f30e687efee93487990c59975c09a7791bf19c2884ff

axiom-rational-record run "$assertion" --input-sha256 "$input_pin" \
  --schema-sha256 "$schema_pin" --result-schema-sha256 "$result_schema_pin" \
  --claim-id mean-grid-strict-bound --expect-status REJECTED \
  --output-dir "$work/export"

# Inspect the actual local artifacts before pinning their raw bytes.
python -m json.tool "$work/export/record.json"
python -m json.tool "$work/export/report.json"
record_pin=$(python -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "$work/export/record.json")
report_pin=$(python -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "$work/export/report.json")

axiom-rational-record recheck "$assertion" --input-sha256 "$input_pin" \
  --schema-sha256 "$schema_pin" --result-schema-sha256 "$result_schema_pin" \
  --claim-id mean-grid-strict-bound --expect-status REJECTED \
  --record "$work/export/record.json" --record-sha256 "$record_pin" \
  --report "$work/export/report.json" --report-sha256 "$report_pin"
```

Successful replay returns `consistent: true`, `assertion_recomputed: true`
and `recorded_status: REJECTED`: the recorded counterexample is reproduced,
not a successfully accepted assertion. The accepted and inconclusive fixtures
can also be exported and replayed using their independently reviewed pins and
claim IDs. No optional solver, GPU, external model or network is required.
No empirical data was used in these examples.

## Independent replay and limits

Keep the original assertion, both reviewed schema versions, complete CVR and
original canonical report together. For received evidence, use an independently
reviewed source of every expected raw digest, claim identity and outcome.
Computing all expected pins solely from a received package does not create
independent evidence. If the CVR declares a producer commit, pass the independently
reviewed exact 40-character value through `--source-commit` during replay.
The exporter and replayer support `--claim-kind` (default `axiom_claim`).
A consumer using `library_entity` must independently establish the existing
claim correspondence; no registry admission is granted.

Replay checks the exact raw record and report pins, validates the CVR schema,
then reruns the rational grid checker under the independently reviewed
assertion/schema/claim/status expectation. It validates the recomputed result
against the pinned rational result schema. Its actual canonical report bytes
must equal the received report. It reconstructs the complete CVR (including the
record ID), retaining the validated historical timestamps and compares every
record byte. Rehashing a forged witness, count, status or malformed report
and CVR still fails replay. Chronological timestamp consistency is checked,
but historical execution time is not authenticated. Producer identity or
source independence is not established by a revision string or hashes.

All original checker limits remain: max 256 KiB assertion; up to 8 variables,
32 assumptions, 8 terms per constraint and 10,000 finite grid assignments;
reduced rational literals with bounded numerator and positive denominator.
Result/record readers are bounded at 16 MiB. No submitted executable code,
unbounded quantification, binary floats or external evaluator. This is a
controlled local workflow, not an untrusted-input service security boundary.

Exit 0 for run/recheck means the explicitly expected scoped check succeeded
(including REJECTED and INCONCLUSIVE); exit 2 with empty stdout indicates a
failure. Export requires a new output directory and will not overwrite one;
failed I/O can leave incomplete output, which is not an archive to ingest.
The CVR method is not a general proof certificate. Canonical admission,
scientific interpretation and producer authentication remain explicitly
unestablished. The [0.4 mixed plan](CHECK_PLAN_0.4.md) supports independently pinned archived rational CVR replay. This does not turn a plan result into a scientific verification record.
