# AXIOM Claim Bundle 0.1

**Status:** Initial implementation contract. Experimental; not a ratified interoperability standard.

## Purpose

A claim bundle packages claims, scope, assumptions, evidence references, verification records, and integrity fingerprints in a portable directory. It is the first vertical slice of AXIOM's proposed verification interface.

## Layout

- `bundle.json`: manifest conforming to `src/axiom/schemas/claim-bundle-0.1.schema.json`.
- Evidence files: paths relative to the bundle directory, each with a SHA-256 digest.
- Verification records: typed method/outcome, backend identity/version, declared scope and assumptions, evidence references, and timestamps.

## Validation

Install with `python -m pip install -e .`, then run:

```sh
axiom-validate examples/minimal
python -m unittest discover -s tests -v
```

For all optional solver tests install `python -m pip install -e ".[z3]"`. The core suite skips the Z3 module when unavailable.

The validator checks JSON Schema Draft 2020-12, unique identifiers, claim/evidence references, method/outcome consistency for `PROVED`, `TESTED`, and `REPRODUCED`, UTC-offset-aware ISO timestamps and ordering, path confinement, and SHA-256 integrity of every evidence file.

It refuses absolute paths, parent traversal, symlinks, missing files, non-regular files, and hash mismatches. It reads evidence bytes only; it does not execute submitted code, proofs, notebooks, or binaries.

## Outcome semantics

- `PROVED` is reserved for a formal-proof method. The bundle records the backend, version, assumptions, scope, and evidence, but this validator does **not** check the proof.
- `TESTED` records a test outcome, not a proof.
- `REPRODUCED` records a reproduction outcome, not proof of a universal claim.
- `DISPROVED` records a counterexample or failing check within its declared scope.
- `PARTIALLY_VERIFIED`, `INCONCLUSIVE`, and `UNSUPPORTED` preserve uncertainty and capability limits.

The validator checks consistency of these labels, not whether the label is deserved. A successful bundle validation means only that the package is structurally consistent and its referenced evidence bytes match their declared hashes. It does not establish scientific truth, authenticate the submitter or backend, execute a verifier, or prove that a formalization captures the intended real-world claim.

## Deliberate non-goals for 0.1

- No arbitrary code execution or plugin loading.
- No network access or automatic artifact downloads.
- No cryptographic identity/signature scheme.
- No solver or proof-assistant integration.
- No claim that JSON Schema alone provides semantic verification.

These boundaries keep the first implementation small, inspectable, and safe. Backend adapters should be added only after the bundle contract and trust boundaries are reviewed.
