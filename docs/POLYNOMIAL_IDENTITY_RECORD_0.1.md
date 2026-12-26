# Portable formal polynomial verification record 0.1

The existing Common Verification Record 0.1 supports a formal_proof method.
This profile records a fresh **independent integer certificate verification**,
not the producer's rational normalization. ACCEPTED means the submitted
formal polynomial identity was independently established; REJECTED means an
actual exact original-expression counterexample refuted that identity.
Neither status establishes any broader informal or scientific claim.
INCONCLUSIVE non-proof results cannot be exported as a formal record.

The unchanged common CVR schema binds an AXIOM-local claim ID to exact
assertion bytes, an exact accepted/rejected certificate, the three schema
digests (assertion, certificate, CVR) and the independent verifier report.
The report is exactly the same canonical bytes as the standalone certificate
verifier. The record ID is the digest of the canonical compact JSON record
without the record_id field or final newline. Both record and report files
use canonical compact JSON plus LF. Export creates a new local directory
with the four named files (assertion.json, certificate.json, report.json,
record.json); it does not overwrite an existing directory.

Recheck requires independent pins for all four artifacts and schemas,
claim ID, expected outcome and full declared AXIOM revision. It recomputes
the independent certificate verification, compares the full exact report
and reconstructs the complete CVR with the recorded offset-aware timestamps.
Original timestamps, source commit and producer identity are declared,
not authenticated. Paths inside received records are not followed. Valid
alternative refuting witnesses can have their own distinct CVR; altered
false witness or coefficient maps cannot be legitimized by coordinated
rehashing. No canonical registry import is performed.

## Actual formal demonstration

Use examples from the symbolic identity and certificate docs. From AXIOM
root, independently select the reviewed verifier revision (AXIOM_COMMIT,
a full SHA, not read from the incoming record), then:

```sh
CASE=distributive
STATUS=ACCEPTED
P=fd6b3d13461d6e30e7561f9ea56188b03f65f4661fba6bd515c1a52286292fc8
S=90570c13b8f23206efb35671e95f3d021575b8513a6598793356777fa5a3beb2
CS=a32cf479c230963f7e0ec8d3c9d5f280ba2aebe33538b7cbf49e4699bdffa4cb
VS=a7460f4a781caa37b77a34f0395c0dc0be32fb5b198b7e60ac272d163f352e4b
C=a67857a4126ce46de7c3bf8b458886a4aa8e520cb618b5f37b640f2295faae8a
axiom-identity-certificate create "examples/polynomial-identity/$CASE.json" --input-sha256 "$P" --schema-sha256 "$S" --certificate-schema-sha256 "$CS" --expect-status "$STATUS" > certificate.json
axiom-identity-record export "examples/polynomial-identity/$CASE.json" --input-sha256 "$P" --schema-sha256 "$S" --certificate certificate.json --certificate-sha256 "$C" --certificate-schema-sha256 "$CS" --cvr-schema-sha256 "$VS" --claim-id "$CASE" --source-commit "$AXIOM_COMMIT" --expect-status "$STATUS" --output-dir formal-record
```

Record hash changes with real timestamps. Preserve it in a separately
reviewed manifest, alongside the exact report hash; do not derive trust
from received record fields. After independently pinning R and H (record
and report hashes respectively), recheck:

```sh
axiom-identity-record recheck formal-record/assertion.json --input-sha256 "$P" --schema-sha256 "$S" --certificate formal-record/certificate.json --certificate-sha256 "$C" --certificate-schema-sha256 "$CS" --cvr-schema-sha256 "$VS" --claim-id "$CASE" --source-commit "$AXIOM_COMMIT" --expect-status "$STATUS" --record formal-record/record.json --record-sha256 "$R" --report formal-record/report.json --report-sha256 "$H"
```

Actual independently recomputed report hashes and outcomes:

| Case | Outcome | Report SHA-256 |
| --- | --- | --- |
| distributive | ACCEPTED | e5732d48327c8751c7f9abe2e4b478cd99fb0ff1c42185ee9970bc3dd7b3f78e |
| binomial | ACCEPTED | 2f5a07e2eb8a21f4cc4219383754be2fc36794a4d10a44c0e302ca3283e48334 |
| off-by-one | REJECTED | 10b1412687c0eb04f018a2caaa18e977afd1bb70a1558c3f7b0d9643fef7172e |

Set CASE/P/C/STATUS from the [certificate examples](POLYNOMIAL_IDENTITY_CERTIFICATE_0.1.md)
and use a new output directory for each. Successful recheck exits 0 and
returns consistent=true, recorded_status preserved. The rejected example
is a counterexample, not an accepted proof. Invalid inputs, missing
certificate, altered CVR or report, inconclusive proof claim, or mismatching
expected status exits 2 without a success result. No Lean execution,
scientific admission, consumer registry mutation or authentication.
