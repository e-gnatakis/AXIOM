# Explicit local checks 0.1

`axiom-check` is an allowlisted local method router. It reuses existing checks,
does not infer a method from a natural-language claim, and never invokes an
arbitrary executable or a remote service. It currently supports only
`validate-bundle` and `replay-exact`; other methods fail before checking artifacts.

Install from checkout with `python -m pip install -e .`.

## Examples

```sh
axiom-check validate-bundle examples/minimal
```

The versioned [JSON Schema](../src/axiom/schemas/local-check-0.1.schema.json)
declares the success envelope `AXIOM-LOCAL-CHECK/0.1`. Its status is
`VALIDATED` when bundle structure and evidence integrity pass. It binds the
exact parsed manifest bytes and trusted built-in schema hashes; the manifest
contains the independently verified evidence hashes. The manifest read is
limited to 16 MiB. No claims are executed or judged.

For replay, first produce the synthetic archive using the existing backend:

```sh
axiom-exact-pairs run examples/exact-pairs/reference.json examples/exact-pairs/candidate.json \
  --statement examples/exact-pairs/statement.txt --claim-id exact-fixture \
  --expected-count 2 --expected-keys examples/exact-pairs/expected-keys.json \
  --output-dir exact-output

axiom-check replay-exact examples/exact-pairs/reference.json examples/exact-pairs/candidate.json \
  --statement examples/exact-pairs/statement.txt --claim-id exact-fixture \
  --expected-count 2 --expected-keys examples/exact-pairs/expected-keys.json \
  --record exact-output/record.json --report exact-output/report.json --expect-status REJECTED
```

The router reads all six artifacts once for exact replay and records their
role and SHA-256. It requires the caller's independently reviewed expected
key manifest. The recheck returns `CONSISTENT` while the recorded comparison
is `REJECTED` (one mismatching pair). A run can be consistent with a negative
result: never infer a successful claim from a successful replay.

All successful envelopes preserve the backend-specific `result`, carry
`claim_outcome: null`, and explicitly set `proofs_executed`,
`truth_established`, `producer_authenticated`, and
`canonical_promotion_authorized` to false. The schema describes success
envelopes, not a signature or independently verified evidence.

Exit 0 means the chosen check completed as specified; invalid inputs, an
unsupported method, mismatched replay or unmet status expectation exit 2
without a success envelope. The router writes only stdout; the backend
artifacts and registries are not changed. The standalone interfaces are
unchanged. Lean and Z3 have separate adapters, not routed methods here.

Consumers must verify original raw artifacts and independently review claim,
statement and expected key scope; a schema-valid envelope alone does not
authenticate the producer or authorize admission to a canonical registry.
Run only on controlled local inputs. This is not a network service or a
security sandbox.

### Validate a received envelope

For a parsed JSON envelope, call
`axiom.local_check.validate_result_envelope(report)`. It enforces closed,
method-specific result fields and cross-checks the repeated manifest or
expected-key digest against its corresponding provenance entry. It also checks
the validated evidence count against the returned evidence IDs. It raises on
disagreement. Standard JSON Schema only checks shape and constraints; it
cannot express cross-field instance equality. Neither the schema nor this
helper proves that a fully fabricated but self-consistent envelope is genuine.
Independently pin and inspect raw artifacts, and run the actual replay.

### Recheck a saved envelope against independently pinned inputs

For either method, add `--compare-envelope FILE` and repeat `--pin ROLE=SHA256`
for **every** required input role. The digest values must come from an
independently reviewed manifest or trusted local copies, not from the
received envelope. The command checks the saved shape, rejects duplicate
JSON members, compares its full provenance against those external pins,
recomputes the chosen backend using caller-supplied arguments and files,
and compares all fields in deterministic canonical JSON (object key order
and whitespace are immaterial). It outputs the newly recomputed envelope
only on success. No received path, method, or code is executed.

Example using the local trusted example bundle (POSIX shell):

```sh
axiom-check validate-bundle examples/minimal > saved.json
bundle_id=$(python -c 'import json; print(json.load(open("examples/minimal/bundle.json"))["bundle_id"])')
manifest=$(sha256sum examples/minimal/bundle.json | cut -d' ' -f1)
schema=$(sha256sum src/axiom/schemas/claim-bundle-0.1.schema.json | cut -d' ' -f1)
axiom-check validate-bundle examples/minimal --compare-envelope saved.json \
  --expect-bundle-id "$bundle_id" --pin "bundle_manifest=$manifest" --pin "schema=$schema"
```

For `replay-exact`, pass the same explicit claim, statement, claim kind,
count and optional status/source/report expectations as in the original
check plus all six pins (`reference`, `candidate`, `statement`,
`expected_keys`, `record`, `report`). The separately pinned record
includes historical timestamps; a regenerated record with new timestamps
is not byte-identical to it, even when the exact comparison agrees.
The report and source-field check flags in the original and recomputed
envelopes must also agree, so pass the same optional expectations. The
bundle manifest pin binds the entire claim/evidence list; bundle ID is
also explicitly required for this mode, not a single inferred claim ID.

Missing, duplicate, malformed or mismatched pins, unsafe regular-file
reads, wrong scope, inconsistent evidence or a changed result fail with
exit 2 and no success output. The same envelope format and false
authentication/truth/promotion flags remain in force. This trusts the
independently pinned artifacts and local AXIOM checkout, not the sender.
It is an offline controlled-directory consumer, not a filesystem sandbox
against an adversary concurrently rewriting parent directories.
