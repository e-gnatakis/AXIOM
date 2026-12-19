# AXIOM Package Specification 0.1

A package is one UTF-8 JSON object.

## Required top-level fields

- `format`: exactly `axiom.package/0.1`
- `claim`: object with non-empty `id`, `statement`, and `scope`
- `evidence`: array of uniquely identified evidence objects
- `results`: object with `status` and `evidence_refs`

Optional fields: `assumptions` (string array), `limitations` (string array), `artifacts` (array).

## Evidence

Each evidence object has `id`, `kind`, and `description`.

Supported kinds: `formal_proof`, `test`, `reproduction`, `source`, `dataset`, `review`.

- `formal_proof` requires `backend`.
- `test` and `reproduction` require `outcome`: `passed`, `failed`, or `inconclusive`.

## Result statuses

`PROVED`, `DISPROVED`, `TESTED`, `REPRODUCED`, `PARTIALLY_VERIFIED`, `INCONCLUSIVE`, `UNSUPPORTED`.

`PROVED` requires referenced `formal_proof` evidence. `TESTED` requires referenced passed test records. `REPRODUCED` requires referenced passed reproduction records. `DISPROVED` requires referenced failing evidence or a recorded counterexample.

These are structural consistency rules. The MVP does not inspect proof terms, execute tests, or independently reproduce results.

## Artifacts

An artifact has a package-relative `path` and lowercase hexadecimal `sha256` digest. Paths may not be absolute or traverse outside the package directory. When artifact checking is enabled, the validator hashes the local bytes and compares the digest.

## Trust model

The package is a claim/evidence envelope, not a trust oracle. Backend attestations are declarations until a backend-specific verifier checks them. Hashes establish byte integrity only. Package authorship, backend identity, environment provenance, and signatures are not authenticated in v0.1.
