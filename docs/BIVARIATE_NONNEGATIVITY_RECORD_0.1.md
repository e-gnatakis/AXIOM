# Portable bivariate box verification record 0.1

This fixed formal record profile uses the unchanged Common Verification
Record 0.1 schema and its formal_proof method. The submitted exact
polynomial and both rational coordinate intervals are bound by assertion
bytes; the independently verified certificate binds exact root and leaf
tensor matrices, complete dyadic rectangle coverage, or an exact negative
rational point inside the rectangle. ACCEPTED proves nonnegativity over
the whole declared rectangle; REJECTED refutes it with the independently
evaluated original expression. No incomplete certificate/INCONCLUSIVE
proof record, no general positivity theorem or scientific claim.

The profile uses the existing shared formal record transport with a fixed
box verifier (independent direct integer monomial tensor transform, not
producer normalization or split). Canonical standalone verifier report
bytes are unchanged. No schema changes. The common CVR subject lists
assertion and certificate, configuration includes the three exact schema
pins, and report digest binds fresh independent verification. AXIOM-local
claim ID only. New local output directory contains exact assertion.json,
certificate.json, report.json, record.json. No overwrite.

Recheck independently pins all four bytes and three schemas, claim ID,
expected status and full declared verifier/source revision, then rechecks
the certificate and compares exact report plus reconstructed CVR with
validated historical offset-aware timestamps. No paths from received
records followed. Declared revision, time and producer identity are not
authenticated. False coefficient, path/axis/bounds/coverage or negative
witness remains unverified even if all reported hashes are recomputed
against independently pinned assertion. A different legitimate refuting
rational point may have a separate valid record. Canonical registry
admission is not authorized by this profile.

## Actual formal demonstration

From AXIOM root, independently select full reviewed AXIOM_COMMIT (declared
source revision, not taken from a received record), then:

```sh
CASE=sum-squares
STATUS=ACCEPTED
P=70f4211d9f277b4abccae4ef32f27cfd8d4c944e5c3591a243dba40719181326
S=fe1e5286267f7c3ddc34248f8d6a2030f56f8f5dcf821dbd256eda3ecef7735f
CS=d7c59997ca50f0fb5883e4fcc2f1a9052a780f1f9c21f663fd2545cbde0f3fd2
VS=a7460f4a781caa37b77a34f0395c0dc0be32fb5b198b7e60ac272d163f352e4b
C=6c02398bdc8d26c503fb3233a960f2887e6f5110f2ebd1bf7d90dcedf60b8367
axiom-box-certificate create "examples/bivariate-nonnegativity/$CASE.json" --input-sha256 "$P" --schema-sha256 "$S" --certificate-schema-sha256 "$CS" --expect-status "$STATUS" > certificate.json
axiom-box-record export "examples/bivariate-nonnegativity/$CASE.json" --input-sha256 "$P" --schema-sha256 "$S" --certificate certificate.json --certificate-sha256 "$C" --certificate-schema-sha256 "$CS" --cvr-schema-sha256 "$VS" --claim-id "$CASE" --source-commit "$AXIOM_COMMIT" --expect-status "$STATUS" --output-dir box-record
```

Record hashes change with real timestamps. Preserve R and H (record and
report digest) in a separately reviewed manifest, then:

```sh
axiom-box-record recheck box-record/assertion.json --input-sha256 "$P" --schema-sha256 "$S" --certificate box-record/certificate.json --certificate-sha256 "$C" --certificate-schema-sha256 "$CS" --cvr-schema-sha256 "$VS" --claim-id "$CASE" --source-commit "$AXIOM_COMMIT" --expect-status "$STATUS" --record box-record/record.json --record-sha256 "$R" --report box-record/report.json --report-sha256 "$H"
```

Actual report hashes (identical to standalone independent verifier):

| Case | Outcome | Report SHA-256 |
| --- | --- | --- |
| sum-squares [-1,1]² | ACCEPTED | 0d64bafc9f1af526e2f8546e1abba93d7b10eba864ea616ca933d835035d7af5 |
| asymmetric shifted squares | ACCEPTED | bea87a758a93fc4827fc0102467358323a2ba5d2db3a37ae9eded2b24abf763c |
| negative | REJECTED | c2a11f1ce0cd49a73301b4c3cc2feb15f6120963571fd2a0d285d9ed4a5a9c1e |

Use CASE/P/C/STATUS from [certificate examples](BIVARIATE_NONNEGATIVITY_CERTIFICATE_0.1.md)
and a new directory each time. Unresolved produces no certificate or CVR.

## Actual Library interoperability

A separate independently reviewed LibraryOfAlexandriAI checkout at
1ede2bf1704fc677006a207ade9d1b36362e510a contains the classical product-square
demonstration under experiments/formal-box-cover/. The source ASTs,
independently frozen tensor expectations and original producer reports
were preserved by Library. No source bytes recopied into AXIOM. Actual
certificate creation, independent verification, CVR export and recheck
on those stable files reproduced:

| Library case | Assertion SHA | Certificate SHA | Fresh independent report SHA | Outcome |
| --- | --- | --- | --- | --- |
| product-square | 2f076a79559f2bf349d760e59184197f48af4b16d1628fba2bf33f707f2675c0 | 679d08f3422221ca5a6a7e1658d09e547c60f63a91905a0ab2a97ef6df62ce2b | 09ff45c99636e92bf4227a1a08b5de982246f0bf209fd4f465caea83bac44e28 | ACCEPTED |
| false-negative | d9afde942de75116eb9f623464405d58362cdd1eaaf280e2d9cc88681da3c51a | 2bcde08776584d18db36cd0ee1aff9b2113af6265c033e085d78d3809fd63b0e | 02c6bfcd682725983451c8dc9e27754fd8fccec776f2f74f11bee7b6f1b1b7da | REJECTED |

Use the same commands with assertion path to the separately trusted local
Library checkout, and claim IDs library-box-product-square /
library-box-false-negative. Fresh product-square has 11 certified leaves;
the shifted false example has actual negative witness. The non-dyadic-root
case reproduced the original inconclusive report, certificate creation
exit1, record export exit2 without directory or stdout. These associations
are noncanonical formal demonstrations, not empirical/scientific truth
or a new mathematical discovery.

Successful recheck exits 0 consistent=true with preserved recorded_status;
invalid input, certificate, record, report or mismatching expected status
exits 2. Existing identity and univariate interval formal CVR profiles
are unchanged.
