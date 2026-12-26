# Common Verification Record 0.1

**Format identifier:** `AXIOM-VERIFICATION-RECORD/0.1`  
**Schema:** `src/axiom/schemas/verification-record-0.1.schema.json`

## Purpose

The Common Verification Record (CVR) is a portable, immutable-style description of one verifier execution. AXIOM produces records; evidence and knowledge systems such as LibraryOfAlexandriAI can ingest them without depending on AXIOM's internal backend result format.

A CVR records what was checked, by which tool and version, against which exact inputs, with what outcome, and under which assumptions. It does **not** assert that a scientific statement is true merely because a backend returned `ACCEPTED`.

## Outcome semantics

- `ACCEPTED`: the named backend accepted the submitted verification subject under its recorded rules.
- `REJECTED`: the backend explicitly rejected the submitted subject.
- `INCONCLUSIVE`: no reliable accept/reject result was obtained (timeout, tool error, malformed report, unsupported condition, etc.).

These are backend execution statuses. They must not be silently mapped to claim-level outcomes such as PROVED, DISPROVED, or scientifically established. A consumer must retain the backend status and separately assess whether the formal statement faithfully represents the referenced claim.

## Claim reference

`claim.reference.kind` is one of:
- `library_entity`: `value` is an entity ID in LibraryOfAlexandriAI.
- `axiom_claim`: `value` is a claim ID in an AXIOM Claim Bundle.
- `uri`: `value` is an external, stable URI.

`statement_digest` is SHA-256 over the exact UTF-8 bytes of the formal or textual statement used as the verification target. It is not a digest of a paraphrase.

## Provenance and reproducibility

The record binds the run to:
- backend name/version and optional build digest;
- exact subject files and SHA-256 digests;
- configuration and dependency/lock files when applicable;
- timestamps, timeout, elapsed time, exit code and sandbox description;
- optional report media type, digest and URI;
- producer identity/version and source repository/commit.

Paths are descriptive relative paths, not permission to fetch or execute content. Consumers must verify available artifact digests independently. A URI alone is not integrity evidence.

## Trust and limitations

Producers should include all material trust assumptions and limitations. For formal proof comparison, these normally include trust in the challenge theorem statement, its transitive imports, toolchain, and declared axiom policy. A CVR does not prove that the formal statement captures an informal mathematical or scientific claim.

## Interoperability rules

1. Preserve the original record and all digests.
2. Reject unknown schema versions rather than guessing their meaning.
3. Do not change `status` during ingestion.
4. Do not infer or create scientific relations solely from a CVR.
5. Link a CVR to a Library claim only when the referenced entity exists and the statement identity has been checked.
6. Treat missing report bytes as unavailable evidence, not as a successful verification.

## Versioning

The 0.1 schema is intentionally strict. Incompatible changes require a new format identifier and schema file. Optional fields may be added only in a compatible schema revision with explicit versioning policy.

## Lean comparator export

Keep generated files outside the project. From the AXIOM root after installation,
run the adapter in the [pinned sandbox environment](LEAN_ADAPTER_0.1.md).

```sh
axiom-lean-verify examples/lean-comparator > lean-accepted.json
axiom-lean-export lean-accepted.json examples/lean-comparator \
  --library-claim claim-fixture-nat-add-zero > accepted.cvr.json
```

The example claim only exists in the Library test registry. The optional
`--source-commit` identifies the AXIOM producer revision when known. Export
checks the original project and a complete adapter result, including the
selected configuration. A preflight error without an execution manifest
cannot be exported. A complete inconclusive execution can be exported if
the original inputs are still available and match.

The statement artifact is the **whole trusted challenge module**, including
its original whitespace and final newline. The selected theorem names and
axiom policy are bound by the active comparator config in the adapter report.
The report digest covers the exact adapter JSON file bytes, including any
trailing newline. The record ID uses this hash to prevent importing the
same execution under multiple labels. Retain the report, project and CVR
together. Hashes alone cannot authenticate a report or establish that a run
occurred. Review the report for local paths and diagnostics before sharing.

### Cross-repository check

The integration workflow checks out a pinned LibraryOfAlexandriAI revision
for testing only. With the two unmodified adapter outputs named
`lean-accepted.json` and `lean-rejected.json` in a separate directory, run

```sh
python tests/e2e_lean_library.py ../LibraryOfAlexandriAI path/to/reports
```

The check exports both reports, stages them in isolated candidate registries,
compares every CVR field, then changes one byte of each report and expects
refusal. It never writes to the Library catalogue or promotes a claim.

For both outcomes the integration test also removes one kernel report,
recomputes the report hash and record ID, then requires independent refusal
by the AXIOM exporter and the Library importer. A mismatch in the hash alone
would leave the semantic check untested. Duplicate JSON keys are rejected
before interpreting comparator output, configuration, or exported reports.

### Offline recheck

Use an independently reviewed binding for the expected claim. For example, an
EXP-020 coefficient artifact contains a project, an adapter report and a record.
From the unpacked artifact root, with the reviewed Library checkout at
`../LibraryOfAlexandriAI`, run

```sh
axiom-lean-recheck coefficient/record.json coefficient/adapter.json coefficient/project \
  --bindings ../LibraryOfAlexandriAI/experiments/exp020-lean/registry/lean-bindings.json \
  --library-claim claim-exp020-c-a03-b30-c12 \
  --source-commit "$(cat axiom-commit.txt)"
```

The binding maps the expected ID to a SHA-256 `statement_digest` for the
challenge module and a list of permitted active configuration hashes under
`config_sha256`. Review the module, imports, and configuration separately.
Use an independently known producer revision in place of the artifact value
to check the declared revision against that expectation. Omit the option for
records with no declared revision. Supply `--report-sha256` from a separately
trusted manifest to pin the original report bytes.

Both `--expected-project-manifest-sha256` and `--expected-config-sha256` may
be supplied together from an independently reviewed pair (the same pin
vocabulary as comparator execution). Recheck reconstructs the local manifest
and validates both against the archive. Success adds
`external_input_pins_checked: true` and the exact `external_input_pins` object;
without the pair, legacy output is unchanged. This measures offline archive
and input consistency, not proof execution, evidence of execution-time preflight,
or producer identity. The paired inputs do not pin the raw report itself;
separately use `--report-sha256` when known. Paired recheck also rejects
Lake manifest path dependencies (even internal paths). The policy requires a
`packages` array of objects whose `type` is `git` and whose `rev` is a
40-character lowercase hexadecimal string, or an empty array. A path lock
identifies a mutable location, not a pinned revision. This is not a full Lake
manifest schema check: other package fields, including name and URL, are not
validated by this policy. Legacy recheck without the pair remains unchanged,
including for such historical archives. A separately supplied raw-report
digest does not relax the paired dependency restriction. Git revision
metadata is not dependency-byte authentication or full transitive integrity.

When a separate data pipeline generates the theorem, pass
`--reconstructed-challenge /path/to/generated.lean`. AXIOM compares the
bytes with the challenge module selected by the checked comparator
configuration, including comments and line endings. On success it adds
`reconstructed_challenge_checked: true`. Without the flag the output is
unchanged. All binding and report checks still apply. The caller must
review how the external data were decoded and translated into Lean.
Pointing this option at the archived file itself adds no evidence.

Exit 0 means the local inputs and the complete reconstructed CVR agree.
Inspect `recorded_status` separately. REJECTED and INCONCLUSIVE records can
also be consistent. Exit 2 indicates invalid inputs or disagreement. No
project code, proof kernels or network requests run during recheck.
The result cannot authenticate the original execution, establish the
scientific claim or detect coordinated replacement of all trusted inputs.
This command reconstructs records from this exporter version.

Automation that needs a particular recorded outcome can pass
`--expect-status ACCEPTED`, `--expect-status REJECTED` or
`--expect-status INCONCLUSIVE`. A mismatch exits with code 2 and leaves
standard output empty. Omitting the flag checks consistency for any of the
three outcomes. The integration workflow also exercises the archived
[EXP-020-E project](https://github.com/e-gnatakis/LibraryOfAlexandriAI/tree/cd2524039210aef5d688c3f4dbb339f1fa2052f8/experiments/exp020-lean/evidence/50606046735)
using a fixed claim, configuration binding, producer revision and report digest.

## Exact pairs

Use a separate claim for each exact equality question. The Python API takes
two sequences of unique string keys and nonempty byte values, plus an expected
positive count. Supply the original files, exact UTF-8 statement and projection
recipe as bytes. The adapter hashes them without executing the recipe.

```python
from axiom.exact import run

a, b = b"1\n2", b"1\n3"
def rows(data):
    return [(str(i), row) for i, row in enumerate(data.splitlines())]

record, report = run(rows(a), rows(b), expected_count=2,
    claim_id="two-lines", statement=b"Both indexed lines match.",
    projection=b"Zero-based splitlines, excluding line endings",
    reference_bytes=a, candidate_bytes=b)
assert record["verification"]["status"] == "REJECTED"
```

ACCEPTED means every projected value matched byte for byte. REJECTED means
at least one value differed after key alignment. Invalid counts, missing
keys and duplicate keys raise an error without exporting a verdict. Agreement
does not authenticate either file, prove independence or certify a physical
model. Review the caller's projection and independently regenerate it.

Subject paths are logical names. The deterministic report uses sorted compact
ASCII JSON with no trailing newline. Each projection digest covers a JSON
object mapping keys to lowercase hex values with the same encoding. The
record ID hashes the entire record excluding its own ID, including execution
timestamps. Compare report digests across runs rather than expecting equal IDs.

### Portable keyed-byte comparison and offline recheck

The optional `axiom-exact-pairs` CLI makes a restricted form of the exact
pairs API reproducible. It parses the following versioned JSON input directly:

```json
{"format":"AXIOM-KEYED-BYTES/0.1","rows":[{"key":"sample:a","hex":"0102"},{"key":"sample:b","hex":"80"}]}
```

The two files each contain unique, nonempty string keys and nonempty,
lowercase, even-length hex strings. Order is irrelevant; there is no
normalization, numerical coercion, tolerance or executable mapping. Duplicate
JSON members, unknown fields, duplicate observation keys, missing or extra
observations and mismatched key sets fail closed without a verdict. The CLI
accepts local regular files up to 16 MiB each. Generated record and report
bytes must also fit that limit; oversized outputs fail before the output
directory is created, so the CLI never creates an inherently unreplayable
archive because of JSON escaping. Explicit expected count,
claim reference and independently reviewed statement bytes are caller inputs.

```sh
axiom-exact-pairs run examples/exact-pairs/reference.json examples/exact-pairs/candidate.json \
  --statement examples/exact-pairs/statement.txt --claim-id exact-fixture \
  --expected-count 2 --output-dir exact-output

axiom-exact-pairs recheck examples/exact-pairs/reference.json examples/exact-pairs/candidate.json \
  --statement examples/exact-pairs/statement.txt --claim-id exact-fixture \
  --expected-count 2 --record exact-output/record.json --report exact-output/report.json \
  --expect-status REJECTED
```

The new output directory must not already exist. Keep both generated files
and all three original input files. The deterministic report is written as
exact canonical UTF-8 bytes with no trailing newline. A valid comparison
including a mismatch exits with code 0; a malformed input, recheck mismatch
or failed status expectation exits with code 2 and no JSON result on stdout.
Inspect the recorded backend status separately.

Recheck regenerates the keyed projections independently from the archived
bytes, recomputes the report and entire CVR, including the record ID, and
validates exact chronological ordering of the recorded times, including
submicrosecond fractions and UTC offsets, and that creation time equals
completion. The run timestamps are historical claims; recheck does not verify
when the original execution occurred. It compares all fields, not just
hashes, so editing the report and recomputing its record hash cannot turn
a mismatched pair into an accepted comparison. This command supports the
fixed keyed-byte format, not arbitrary caller-defined projection recipes in
older Python API records.

Use `--claim-kind library_entity` for a separately reviewed Library claim
reference (or `uri` for a stable URI). A Library consumer could call recheck
before recording an execution as a candidate, using its own reviewed claim
ID, original statement bytes, and expected count. It must not infer claim-level
proof, automatic registry promotion or scientific truth. Use
`--source-commit` with an independently known producer revision to check
records that declare a revision, and `--report-sha256` for an external
report pin. These are consistency checks, not producer authentication.
The CLI recomputes the supplied keyed-byte projection, not the upstream
raw-data transformation that created those files. That pipeline, sampling
design, source independence and coordinated substitution require separate
verification. Run on controlled local inputs; this is not a hostile-input
multitenant service.

### Bind the expected sampling keyset

Equal counts and pairwise alignment alone do not ensure that the *intended*
observations were compared. Both sources could omit the same observation and
substitute another while retaining their count and alignment. To detect that
failure mode, prepare a separately reviewed manifest of all expected keys
from the comparison design (not from the two untrusted projected files):

```json
{"format":"AXIOM-EXPECTED-KEYS/0.1","keys":["sample:a","sample:b"]}
```

Pass `--expected-keys examples/exact-pairs/expected-keys.json` to **both**
the run and recheck commands above. Both input keysets must exactly match the
manifest, and its length must equal the independently specified
`--expected-count`. The manifest must be a versioned object with exactly
these two fields and a nonempty array of unique nonblank UTF-8 string keys;
duplicate members, duplicate keys and unknown formats are rejected.

The manifest's exact raw bytes are bound by an additional CVR configuration
entry, `{"path":"expected-keys.json","sha256":"..."}`, so a differently
serialized manifest (even with identical membership) or omitting the
manifest on recheck fails record reconstruction. No CVR schema revision is
needed. The report still describes the deterministic byte comparison and
does not change solely because a manifest is present.

The read-only recheck JSON output exposes
`expected_keyset_checked` (boolean) and `expected_keys_sha256` (digest or
null). A Library candidate consumer requiring a reviewed sampling design
should require `consistent: true`, `comparison_recomputed: true`,
`expected_keyset_checked: true`, the independently expected manifest digest,
and the appropriate recorded status. The reviewed claim, statement and count
must still be supplied separately. Unbound older CLI records are compatible:
without a manifest, the recheck can succeed, but `expected_keyset_checked`
is false and `expected_keys_sha256` is null. Do not equate that outcome with
a sample-design-verified comparison.

A manifest cannot establish data provenance, sampling independence, scientific
validity or correctness of the original data transformation. It only
constrains which keyed observations were included in this replay.

## Finite integer assertion export and replay

See [finite portable CVR 0.1](FINITE_RECORD_0.1.md) for bounded integer
assertion execution, complete report export and independently pinned actual
replay across ACCEPTED, REJECTED and INCONCLUSIVE outcomes. Its method is
`test` and its backend is `AXIOM finite integer enumeration`. All existing
CVR transport and consumer safeguards apply.

## Finite rational assertion export and replay

See [rational portable CVR 0.1](RATIONAL_RECORD_0.1.md) for an independently
pinned, exact finite rational assertion and canonical full rational report,
including precise witness rational values. Backend is AXIOM finite rational grid
enumeration, method `test`. The existing CVR schema and trust boundaries remain unchanged.

## Finite polynomial assertion export and replay

See [polynomial portable CVR 0.1](POLYNOMIAL_RECORD_0.1.md) for a pinned,
exact finite polynomial-grid assertion and its canonical complete report,
including precise rational counterexample values. Backend is AXIOM finite
polynomial grid enumeration; method `test`. CVR schema and existing trust
boundaries remain unchanged.
