# Open-source adoption register

**Reviewed:** 2026-12-19  
**Status:** architecture decisions and license checks; no third-party source code vendored.

## Policy

AXIOM is intended to remain free, open, independently usable, and provider-neutral. Prefer linking to mature tools through narrow adapters over copying or reimplementing them. A public repository is not automatically open source: check the exact upstream license and retain required notices before redistribution.

The default branch includes the versioned [Claim Bundle 0.1 contract](CLAIM_BUNDLE_0.1.md), a Python reference validator, a minimal example, adversarial tests, and CI checks for source validation and built-wheel packaging. It also includes an optional [Z3 SMT-LIB adapter](Z3_ADAPTER_0.1.md), installed through the `z3` extra and exercised in CI, plus a [Lean comparator adapter](LEAN_ADAPTER_0.1.md) using pinned Lean 4.37.0 and Lake's sandboxed paranoid comparator.

## Adopt as first-class backend candidates

| Component | Upstream license checked | Intended role | Decision |
|---|---|---|---|
| [Z3](https://github.com/Z3Prover/z3) | MIT ([LICENSE.txt](https://github.com/Z3Prover/z3/blob/master/LICENSE.txt)) | SMT solving and constraint checks | Implemented as the optional first solver adapter (`axiom.backends.z3`); SAT/UNSAT/UNKNOWN remain formula-scoped results, not automatic claim verdicts. |
| [Lean 4](https://github.com/leanprover/lean4) | Apache-2.0 ([LICENSE](https://github.com/leanprover/lean4/blob/master/LICENSE)) | Kernel-checked formal proof backend | Implemented as the first proof adapter using pinned Lean 4.37.0 and `lake comparator --paranoid --json`; requires Linux bubblewrap and a trusted challenge. |
| [Anthropic formal-math](https://github.com/anthropics/formal-math) | Apache-2.0 ([LICENSE](https://github.com/anthropics/formal-math/blob/main/LICENSE)) | Reference corpus and integration test material | Study selectively; do not treat its corpus as an AXIOM dependency or copy individual projects without checking their local instructions and provenance. |
| [python-jsonschema](https://github.com/python-jsonschema/jsonschema) | MIT ([COPYING](https://github.com/python-jsonschema/jsonschema/blob/main/COPYING)) | Reference implementation for JSON Schema validation | It is used by the Python reference validator. Keep the bundle contract language-neutral; do not add a second Rust validator until a concrete interoperability or performance need justifies it. |

## Adopt as development / assurance tooling

| Component | Upstream license checked | Intended role | Decision |
|---|---|---|---|
| [Trivy](https://github.com/aquasecurity/trivy) | Apache-2.0 ([LICENSE](https://github.com/aquasecurity/trivy/blob/main/LICENSE)) | Dependency, secret, configuration and SBOM scanning | Planned, not implemented in the audited CI revision; it is not a runtime dependency. A reviewed dependency/SBOM/security scan remains a release gate. |
| [Superpowers](https://github.com/obra/superpowers) | MIT ([LICENSE](https://github.com/obra/superpowers/blob/main/LICENSE)) | Optional agent-development workflow | Reuse workflow ideas or install as an external developer tool; do not vendor its code into AXIOM. |

## Experimental research-only candidate

| Component | Upstream license checked | Intended role | Decision |
|---|---|---|---|
| [Rattle / AnTT](https://github.com/anthropics/rattle) | Apache-2.0 at repository root ([LICENSE](https://github.com/anthropics/rattle/blob/main/LICENSE)); separate third-party notices apply | Experimental proof-checker and verified-programming-language research | Study as a pinned, isolated comparison backend only. AnTT is a research preview, not maintained, and not accepting contributions. Do not use for production or untrusted code. Review the root NOTICE, AnTT trusted base, bundled third-party notices, cache behavior, and known holes before any execution. |

Rattle is not a drop-in generic solver: it is a Rust-like verified programming language whose contracts and proofs use AnTT. AnTT may be embedded as a Rust library, but its API and research-preview status make it unsuitable as AXIOM's stable first backend. Its documented fast kernel, serializer, elaborator, caches, native extensions, and toolchain are part of the trusted base; important results require the documented fresh-cache slow-kernel recheck, and even that does not erase the stated limitations.

## Not adopted as core dependencies

- [Orca](https://github.com/stablyai/orca) is MIT-licensed, but its practical agent orchestration depends on external model subscriptions. That does not satisfy a guarantee of zero-cost compute. Revisit only if orchestration becomes a concrete need and a genuinely free execution path is available.
- [Hindsight](https://github.com/hindsightai/hindsight) is MIT-licensed, but long-term agent memory is not part of AXIOM's verification kernel. It also introduces data-retention and privacy decisions. Keep it outside the core.
- No hosted API, paid model, cloud database, or proprietary verification service is required by this design.

## Verification semantics that adapters must preserve

1. A Z3 result is relative to the encoded formula, theory, assumptions, and solver configuration. It must not be reported as a proof of a broader natural-language claim.
2. A Lean proof is PROVED only when the submitted theorem is checked by the declared Lean toolchain/kernel and the certificate records the exact source, imports, toolchain, and build result.
3. Solver unknown, timeout, missing backend, malformed encoding, and unsupported theory map to INCONCLUSIVE or UNSUPPORTED, never success.
4. Testing, empirical reproduction, SMT solving, and kernel-checked proof remain distinct evidence classes.
5. Every backend result must include version, invocation, assumptions, inputs, output, exit status, and hashes sufficient for reproduction.

## Implementation order

1. Completed: define the typed claim/evidence/result contract and JSON Schema.
2. Completed baseline: establish the Python reference validator, adversarial bundle tests, and wheel packaging smoke check before adding proof backends.
3. Completed first adapter: optional Z3 SMT-LIB integration with SAT/UNSAT/UNKNOWN, input hashing, version/timeout provenance, input bounds, and focused tests. Reviewed formula-to-claim encodings and isolated execution remain future work.
4. Completed first proof adapter: pinned Lean 4.37.0 Lake comparator with sandbox preflight, source/lockfile hashes, timeout handling, paranoid external checkers, and a deliberately rejected custom-axiom fixture. Browser/hosted orchestration and stronger OS resource quotas remain out of scope.
5. Still open at the acceptance audit: reviewed CI security scanning and complete dependency/license/SBOM inventory. See [acceptance and release status](ACCEPTANCE_AND_RELEASE_STATUS.md).
6. Only then consider broader proof backends such as Rocq, AnTT, or Rattle.

## License and provenance note

The upstream license files listed above were inspected on 2026-12-19. This is a repository-level first-pass review, not legal advice or a transitive dependency audit. No upstream implementation code has been copied into AXIOM in this change. Before distributing a build, generate and review a complete dependency/SBOM and preserve all applicable notices.
