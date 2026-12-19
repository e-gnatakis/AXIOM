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
