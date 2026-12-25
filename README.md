# AXIOM

![Universal Verification Infrastructure](assets/brand/axiom.svg)

AXIOM is a public prototype for an independent verification layer for software, AI agents, and scientific systems.

Its central principle is that **verification must be independent of the claimant**.

[Open-source adoption register](docs/OPEN_SOURCE_ADOPTION.md) · [Claim Bundle 0.1](docs/CLAIM_BUNDLE_0.1.md) · [Lean Comparator Adapter 0.1](docs/LEAN_ADAPTER_0.1.md)

## What AXIOM does

AXIOM provides a common interface for expressing claims, assumptions, evidence, and verification results, with explicit adapters for Lean and Z3. Automatic routing remains a design goal.

It is designed to distinguish formal proof from testing, empirical evidence, and reproducibility.

## Verification outcomes

- `PROVED` — accepted by a formal proof backend within an explicit scope.
- `DISPROVED` — the bundle declares a scoped counterexample or a proof of the negation. A rejected proof alone is insufficient.
- `TESTED` — specified tests were executed and passed.
- `REPRODUCED` — an independent reproduction completed successfully.
- `PARTIALLY_VERIFIED` — only a declared portion of the claim was verified.
- `INCONCLUSIVE` — available checks did not settle the claim.
- `UNSUPPORTED` — no suitable verifier or evidence is available.

These outcomes are not interchangeable. In particular, passing tests is not a mathematical proof.

## Initial scope

![Claim bundle validation includes structure and SHA-256 integrity checks](assets/brand/validation.svg)

The first prototype focuses on:
1. A machine-readable claim and evidence package.
2. Strict structural and consistency validation.
3. Explicit evidence references and SHA-256 artifact integrity checks.
4. Clear limits on what a validation result does and does not establish.

The prototype validator does **not** prove theorem statements, execute arbitrary tests, authenticate backend identities, or establish scientific truth.

## First working prototype

A minimal claim-bundle validator is implemented in [Claim Bundle 0.1](docs/CLAIM_BUNDLE_0.1.md).

```sh
python -m pip install -e .
axiom-validate examples/minimal
python -m unittest discover -s tests -v
```

Install `python -m pip install -e ".[z3]"` for the full test suite. Without this extra the Z3 test module is skipped.

This checks package structure, references, safe evidence paths, and SHA-256 integrity. It does not execute proofs or establish truth.

## Optional Z3 SMT adapter

AXIOM includes an optional, bounded Z3 adapter. Install it with `python -m pip install -e '.[z3]'`. It accepts a single SMT-LIB 2 assertion context and reports `SAT`, `UNSAT`, or `UNKNOWN` with input hash, solver version, and timeout provenance. `UNSAT` applies only to the exact encoded formula and assumptions; it is not automatically a proof of a broader natural-language claim. The adapter does not execute submitted programs, but solver inputs are still untrusted computational workloads and should be isolated when supplied by unknown parties. See [Z3 Adapter 0.1](docs/Z3_ADAPTER_0.1.md).


## Optional Lean proof comparator

AXIOM includes a first formal-proof adapter using the pinned Lean 4.37.0 toolchain and Lake's `comparator` command. It compares named solution theorems against a trusted challenge, enforces an explicit permitted-axiom list, and runs Lean's kernel plus the toolchain's paranoid external checkers inside Lake's bubblewrap sandbox.

The adapter requires Linux, bubblewrap, a non-root user, a generated Lake manifest, and a clean workspace. It records source/configuration hashes, toolchain, comparator report, and exit status. It returns `ACCEPTED`, `REJECTED`, or `INCONCLUSIVE`; it does not automatically map comparator acceptance to an AXIOM claim verdict. The challenge and its transitive imports must be trusted and reviewed. See [Lean Comparator Adapter 0.1](docs/LEAN_ADAPTER_0.1.md).

## Sharing a Lean result

Use [Common Verification Record 0.1](docs/COMMON_VERIFICATION_RECORD_0.1.md)
and `axiom-lean-export` to bind a complete run to a reviewed statement. The
consumer checks the original files again. Keep the report and inputs together.

## Recheck an archived Lean record

Use `axiom-lean-recheck` with the original project, report and [reviewed claim binding](docs/COMMON_VERIFICATION_RECORD_0.1.md#offline-recheck). It checks the complete exported record locally without launching Lean. Pass `--reconstructed-challenge generated.lean` to compare a module generated from external data with the archived challenge byte for byte. The output separates consistency from the recorded proof outcome.

## Comparing scientific outputs

[Exact pairs](docs/COMMON_VERIFICATION_RECORD_0.1.md#exact-pairs) compares keyed bytes from two preserved outputs. It emits the same record format as the Lean adapter. Missing or duplicate observations block comparison. Exact disagreement leaves the cause open. The `axiom-exact-pairs` CLI produces and offline-rechecks both report and CVR directly from versioned keyed-byte JSON files; see the [portable comparison example](docs/COMMON_VERIFICATION_RECORD_0.1.md#portable-keyed-byte-comparison-and-offline-recheck).

## Architecture direction

- Agent and tool interfaces
- Typed specification and intermediate representation
- Verification orchestration
- Pluggable proof backends (e.g. Lean, AnTT, Rocq, SMT solvers)
- Evidence and reproducibility backends
- A provenance-aware verification registry

AXIOM aims to integrate existing verification systems rather than reimplement them.

## Principles

- Independent verification
- Explicit assumptions and scope
- Reproducible evidence
- Honest, typed outcomes
- Open interfaces and voluntary interoperability
- No unsupported claims of universal verification

## Status

Early prototype. The project is not yet a mature or deployed verification service.

See the specification and experiment documentation as they are added.

## Reuse and contributions

The project-wide license is pending. The [adoption register](docs/OPEN_SOURCE_ADOPTION.md) describes third-party tools and their respective scopes. Keep source code, fixtures, research data and quoted content separately attributed. Include the source revision, applicable terms and reproduction steps when contributing evidence.
