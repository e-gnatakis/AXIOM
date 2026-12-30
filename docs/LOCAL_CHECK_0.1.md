# Explicit local checks 0.1

`axiom-check` is an allowlisted local method router. It reuses existing checks,
does not infer a method from a natural-language claim, and never invokes an
arbitrary executable or a remote service. It supports
`validate-bundle`, `replay-exact` and `check-smt2`; other methods fail before checking artifacts.

Install from checkout with `python -m pip install -e .`.

## Examples

```sh
axiom-check validate-bundle examples/minimal
```

The versioned [JSON Schema](../src/axiom/schemas/local-check-0.1.schema.json)
declares the success envelope `AXIOM-LOCAL-CHECK/0.1`. Its status is
`VALIDATED` when bundle structure and evidence integrity pass. It binds the
exact parsed manifest bytes and the exact built-in schema bytes used for validation. The built-in schema is read once for this validation, checked against any independently supplied schema pin before structural validation, and the same raw digest is recorded in provenance. This does not authenticate the host or establish an atomic snapshot of all files. The manifest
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
unchanged. Lean has a separate adapter, not a routed method here.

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

### Check a concrete SMT-LIB formula (optional Z3)

Install the optional existing solver with `python -m pip install -e '.[z3]'`.
The explicit third method accepts a single nonempty 1,000,000-byte maximum
UTF-8 SMT-LIB assertion context, a separately reviewed raw SHA-256 pin,
an explicit solver timeout in 1–60,000 milliseconds and expected status:

```sh
printf '(declare-const x Int) (assert (> x 4)) (assert (< x 0))\n' > contradiction.smt2
pin=$(sha256sum contradiction.smt2 | cut -d' ' -f1)
axiom-check check-smt2 contradiction.smt2 --input-sha256 "$pin" \
  --timeout-ms 1000 --expect-status UNSAT
```

The existing allowlisted SMT adapter checks only the submitted formula.
Unsupported commands (including query assumptions, state changes and solver
options), excess size, depth >256 or lexical tokens >100,000, bad digest,
missing dependency, malformed formula or unexpected status fail closed.
The fixed Python worker's external deadline is solver timeout + 5 seconds,
covering parsing and startup. A worker deadline failure is not UNKNOWN:
it returns exit 2 without a success envelope. The solver's actual UNKNOWN
is returned only with its reported reason and an explicit matching expectation.
The worker suppresses model retrieval/output; no proof certificate is produced.
It is not memory-isolated or sandboxed: use trusted controlled local inputs,
not hostile multi-tenant requests. No network or arbitrary executable runs.

The additive method-specific envelope records SAT/UNSAT/UNKNOWN, solver
version, exact input digest/size, both time limits and expected status.
UNSAT is not automatic proof of a natural-language claim. SAT is a
counterexample only if the formula encodes the independently reviewed
negation of the claim. Claim outcome remains null and proof/truth/promotion
flags remain false. Only SAT/UNSAT results are eligible for saved-envelope comparison under
independently supplied settings; UNKNOWN remains an observation. Older
consumers fail closed on unsupported methods.

### Recheck a saved SMT result (SAT or UNSAT only)

Use the original trusted SMT-LIB file, its independently reviewed SHA-256,
expected solver version, solver timeout and expected SAT/UNSAT status.
The saved envelope cannot supply these settings. Example with the optional
Z3 4.16.0 solver and the contradiction example above:

```sh
axiom-check check-smt2 contradiction.smt2 --input-sha256 "$pin" \
  --timeout-ms 1000 --expect-status UNSAT --expect-solver-version 4.16.0 > saved-smt.json
axiom-check check-smt2 contradiction.smt2 --input-sha256 "$pin" \
  --timeout-ms 1000 --expect-status UNSAT --expect-solver-version 4.16.0 \
  --compare-envelope saved-smt.json
```

The version option compares the actual worker's reported solver version.
The replay first validates the saved JSON and its declared metadata against
the independent settings, then reruns the same bounded worker and requires
canonical equality of **every** envelope field. Exit 0 means matching local
results, not an authenticated solver, proof certificate or scientific claim.
The same solver version and timeout do not attest a particular binary, OS,
CPU, dependency set or available resources. Solver decisions can vary with
those conditions; a runtime UNKNOWN or any different result fails closed
with exit 2 and no success envelope. A saved UNKNOWN is not eligible even
if the reason happens to repeat. To observe UNKNOWN, use the ordinary
check without comparison.

Malformed or duplicate JSON, unsafe local files, wrong input/digest,
missing optional dependency, changed version, timeout, nonmatching saved
metadata or result, and worker deadline failures all reject rather than
trusting the received result. No proof, truth or promotion flags change.
