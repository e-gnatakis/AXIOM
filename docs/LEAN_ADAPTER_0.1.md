# Lean Comparator Adapter 0.1

For actual independently pinned archived proof reruns in an outer network-isolated workspace, see [Lean archive replay](LEAN_ARCHIVE_REPLAY_0.1.md). Historical offline recheck and actual kernel execution are separate.

AXIOM's first formal-proof integration delegates to Lean's own sandboxed Lake comparator rather than trying to reimplement proof checking or parsing Lean proof terms.

## What it checks

The adapter invokes:

```sh
lake comparator --paranoid --json
```

Using the trusted challenge configuration, Lake checks that each named theorem in the solution has exactly the same statement as the challenge theorem, that the solution uses only the explicitly permitted axioms, and that the exported proof is accepted by Lean's kernel and the paranoid external checkers bundled with the pinned toolchain.

The adapter returns one of:

- `ACCEPTED` — comparator accepted the named theorems under the configured statement and axiom policy.
- `REJECTED` — comparator ran and rejected the solution.
- `INCONCLUSIVE` — the environment was unavailable, the run timed out, output was invalid, or source files changed during the run.

It deliberately leaves `claim_outcome` and `axiom_outcome` null. Comparator acceptance is not automatically a verdict about a natural-language or scientific claim.

### Reading Lake failures

Lake can return exit code 1 and a general `failure` when an external checker
crashes. AXIOM treats such a run as `INCONCLUSIVE` and keeps the individual
reports. A failed statement comparison or axiom check with a consistent negative
verdict and exit code 1 can yield `REJECTED`. A checker failure overrides that classification.
Skipped kernels after a policy rejection are expected. Export rechecks the
same rule. Rerun historical generic failures before relying on them.

Acceptance requires a sandboxed comparator report version 0.1.0, matching
modules, theorem names and axiom policy, successful dependency resolution,
builds and exports, successful statement and axiom checks, and all six pinned
kernel reports (Lean default, Lean paranoid, lean4lean, nanoda, con-leche,
con-ron). A missing or unexpected checker or a summary alone is inconclusive.
Revisit the report profile when upgrading the toolchain. These consistency
checks cannot establish the authenticity of submitted JSON.

## Toolchain and safety contract

Version 0.1 is deliberately pinned to **Lean 4.37.0**. That release includes `lake comparator`, JSON reporting, the paranoid checker mode, and the Linux bubblewrap sandbox.

Requirements:

- Linux and `bubblewrap` (`bwrap`) on `PATH`.
- A non-privileged user; running as root is refused.
- A regular `lean-toolchain` file containing `leanprover/lean4:v4.37.0`.
- A Lake project (`lakefile.toml` or `lakefile.lean`) and a generated `lake-manifest.json`.
- A clean project with no pre-existing `.lake` directory.
- A valid `comparator.json` naming the challenge module, solution module, theorem names, and permitted axioms.

The adapter never invokes a shell, never passes arbitrary command-line arguments to Lake, never allows `sorryAx` in the solution allowlist, and never uses Lake's `--inadvisably-no-sandbox` escape hatch. It kills the Lake process group on timeout. The wall-clock timeout is configurable from 1 second to 24 hours; this version does not impose a memory quota. Deployments processing hostile submissions should also enforce OS-level CPU and memory limits.

The clean-build requirement is intentional: Lake's comparator documentation requires a clean workspace and a trusted project manifest. Run `lake update` to generate the lockfile, then remove the build directory before invoking AXIOM:

```sh
cd examples/lean-comparator
lake update
rm -rf .lake
cd ../..
axiom-lean-verify examples/lean-comparator
```

## Challenge trust boundary

A comparator result is only as meaningful as its challenge. The challenge statements, Lake configuration, manifest, and every transitive import used by the challenge must be trusted and reviewed. Comparator proves that the solution matches the challenge as written; it cannot determine whether the challenge statement captures the intended informal or scientific meaning.

AXIOM records a deterministic SHA-256 manifest of local Lean sources and project/lock/config files, plus the exact toolchain, comparator configuration, command, timeout, JSON report, and exit code. Dependency revisions are pinned by `lake-manifest.json`.

## Fixture

The checked-in fixture has two outcomes:

- `comparator.json` compares a simple theorem with a valid proof. The adapter should return `ACCEPTED`.
- `comparator-bad.json` selects a solution that relies on a custom unpermitted axiom. The adapter should return `REJECTED`.

For the negative fixture, remove `.lake` again before running:

```sh
rm -rf examples/lean-comparator/.lake
axiom-lean-verify examples/lean-comparator --config comparator-bad.json
```

The command exits 0 for accepted, 1 for rejected, and 2 for inconclusive or preflight failure.

## Limits

- A formal theorem can be correct while its statement is an incorrect formalization of the intended claim.
- Imported libraries and the trusted challenge are part of the trust base.
- `--paranoid` means the independent checkers bundled with Lean 4.37.0; it does not mean every possible external proof checker.
- This is a local adapter, not a hosted proof service, identity system, or resource-isolated multi-tenant execution platform.
- No AXIOM claim bundle is automatically marked `PROVED` by this adapter.
