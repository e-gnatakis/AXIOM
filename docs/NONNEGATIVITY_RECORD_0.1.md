# Portable nonnegativity verification record 0.1

This profile uses the unchanged Common Verification Record 0.1 schema
with formal_proof method. ACCEPTED establishes the submitted polynomial
nonnegative on its exact declared closed rational interval via complete
dyadic Bernstein evidence; REJECTED provides an actual negative rational
witness inside that interval, not a proof of nonnegativity. Independent
integer verifier checks exact per-leaf direct Bernstein transformation,
full coverage and original AST witness, never producer normalization or
subdivision. The standalone verifier report bytes are unchanged.
INCONCLUSIVE non-proof cannot be exported.

The assertion raw bytes bind the exact polynomial and interval endpoints;
certificate raw bytes bind independent root/leaf coefficients and coverage
or an actual refutation. Existing CVR schema binds both subject digests,
the assertion/certificate/CVR schema digests and exact independent report
digest. AXIOM-local claim ID only. New local directory contains exact
assertion.json, certificate.json, report.json, record.json, no overwrite.
Record/report use canonical compact JSON plus LF. The record ID includes
canonical CVR digest, real start/completion timestamps, source revision
declared (not authenticated); record hash varies with time.

Recheck requires independent pins for all four files and three schemas,
claim ID, declared revision and expected status. No paths from an incoming
record are followed. Independent certificate verification runs again,
compares full exact report and reconstructs complete CVR with validated
historical offset-aware timestamps. Altered or rehashed coverage,
coefficients, witnesses, report or record fail closed. No canonical
scientific admission or producer/time authentication.

## Actual formal demonstration

Use examples from the interval certificate docs. From AXIOM root,
independently select the reviewed verifier revision (AXIOM_COMMIT, a full
SHA, not read from the incoming record), then:

```sh
CASE=square
STATUS=ACCEPTED
P=9223e7d1a52349a629a715e98d8208e7d5f45b7a595f530ac97e2faa30fbecde
S=ede1a57b7da8d7cf8d4736fb1fabdd2a4becb7d790c49a72da8cf9a498f0a9af
CS=9cf041aa918c3a7e2dffbc58e0eb5567725d9f21747ff7743905683b54848f23
VS=a7460f4a781caa37b77a34f0395c0dc0be32fb5b198b7e60ac272d163f352e4b
C=ab2fc01f27e8837007ff00fbd7a3b641935c729e58ae87292479038c9e9b09b8
axiom-nonnegativity-certificate create "examples/polynomial-nonnegativity/$CASE.json" --input-sha256 "$P" --schema-sha256 "$S" --certificate-schema-sha256 "$CS" --expect-status "$STATUS" > certificate.json
axiom-nonnegativity-record export "examples/polynomial-nonnegativity/$CASE.json" --input-sha256 "$P" --schema-sha256 "$S" --certificate certificate.json --certificate-sha256 "$C" --certificate-schema-sha256 "$CS" --cvr-schema-sha256 "$VS" --claim-id "$CASE" --source-commit "$AXIOM_COMMIT" --expect-status "$STATUS" --output-dir interval-record
```

Record hash changes with real timestamps. Preserve R and H (record/report
digests) in separately reviewed manifest, then recheck:

```sh
axiom-nonnegativity-record recheck interval-record/assertion.json --input-sha256 "$P" --schema-sha256 "$S" --certificate interval-record/certificate.json --certificate-sha256 "$C" --certificate-schema-sha256 "$CS" --cvr-schema-sha256 "$VS" --claim-id "$CASE" --source-commit "$AXIOM_COMMIT" --expect-status "$STATUS" --record interval-record/record.json --record-sha256 "$R" --report interval-record/report.json --report-sha256 "$H"
```

Actual independently recomputed report hashes:

| Case | Outcome | Report SHA-256 |
| --- | --- | --- |
| square on [-1,1] | ACCEPTED | a34212ce6109791dbf7d58a1d87225021a7f68b969376d0b7c613148920655d7 |
| negative shifted square | REJECTED | f9b81c7b679c9f2604c8aa8ad416acd271b510f0b1eed966d74225fd6281e8db |

Negative uses CASE=negative, STATUS=REJECTED,
P=8337f4f936515f59cb8b1e0f3bb68bfd489ac36c7390781e8409f6713e78cc42,
C=be1d1ee2d49935b554e664bc9ec176e9a91cac10a0223e05d1a6404d22775546.
Use new output directory. Successful recheck exits 0 and
returns consistent=true, preserving the recorded outcome; the rejected
example is independently evaluated refutation. Invalid input, missing
certificate, altered CVR or report, inconclusive proof claim, or mismatching
expected status exits 2 without a success result. Existing identity
record profile remains compatible with its original exact bytes.
