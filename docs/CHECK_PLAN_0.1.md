# Local verification plan 0.1

For the compatible extension that adds finite assertions, see [plan 0.2](CHECK_PLAN_0.2.md). This 0.1 contract remains unchanged.

A plan is a **non-executable, typed specification** for a short ordered sequence of
AXIOM local checks. Declare the method, exact input identity, and expected
backend result for every step. Run the existing independent check routines;
keep their full result envelopes without turning them into a claim verdict.

This is the first local orchestration IR, **not** a general formal
specification language, solver-selection agent, proof generator, execution
workflow, identity service, or scientific adjudicator.

## Run a real three-method example

Use Python 3.10+ and the pinned example's Z3 version:

```sh
python -m pip install -e '.[z3]' 'z3-solver==4.16.0.0'
work=$(mktemp -d)
axiom-plan examples/check-plan/plan.json --root examples \
  --plan-sha256 2dad5c862fa9e72937f4ab7b2e7940baed6dd3ab6ee05487f6fc965b1737949a \
  > "$work/plan-result.json"

axiom-plan examples/check-plan/plan.json --root examples \
  --plan-sha256 2dad5c862fa9e72937f4ab7b2e7940baed6dd3ab6ee05487f6fc965b1737949a \
  --compare-report "$work/plan-result.json"
```

The example is intentionally small and uses synthetic fixtures, not a new
scientific result. Inspect the original [plan](../examples/check-plan/plan.json),
[manifest and evidence](../examples/minimal/), [keyed observations](../examples/exact-pairs/),
[archived comparison](../examples/check-plan/archived-rejection/), and
[SMT formula](../examples/check-plan/contradiction.smt2). The archived
comparison was produced by the actual AXIOM exact-pairs CLI and contains one
match and one mismatch. The encoded integer constraints are inconsistent:
no integer is both greater than four and less than zero.

The successful output is `ALL_EXPECTATIONS_MET` with three distinct nested
results: `VALIDATED` bundle structure and evidence integrity; `CONSISTENT`
replay of a **REJECTED** exact comparison; and `UNSAT` for the supplied
formula with Z3 4.16.0, not for an informal claim. The overall status says
the *specified checks* returned the expected outcomes. It is not three
successful scientific claims. The second command repeats every check and
compares every JSON value with the saved report; it does not merely verify a
hash on the saved report.

For the example the plan pin is published alongside its source. For actual
received evidence, the expected plan pin must come from an independently
reviewed plan and trusted source, not a hash copied from the submitted plan
or report. Review intended step identities, scope, counts, formulas, config,
all artifact bytes and input pins before running. A locally computed hash of
an unreviewed submitted plan does not create independent evidence.

## Typed input

The [JSON schema](../src/axiom/schemas/check-plan-0.1.schema.json) defines
`AXIOM-CHECK-PLAN/0.1`. Its top level is exactly:

- `format`: version identifier above;
- `plan_id`: stable nonblank ASCII identifier (1–160 characters);
- `steps`: ordered array of 1–8 distinct steps, each with a unique `id`.

A step is one of three explicit shapes; unknown fields, unknown versions and
duplicate members (including duplicate IDs) are rejected.

| Method | Required fields besides `id` and `method` | Expectation |
| --- | --- | --- |
| `validate-bundle` | `bundle` (relative directory), `manifest_sha256`, `schema_sha256`, `expected_bundle_id` | Actual pinned manifest and built-in schema validate, evidence hashes match, and bundle ID matches |
| `replay-exact` | `artifacts` (exactly `reference`, `candidate`, `statement`, `expected_keys`, `record`, `report`), `claim_id`, `claim_kind`, `expected_count` (integer), `expected_status`; optional `source_commit` | Exact-pairs replay under independently reviewed claim/keys and count; recorded status must match `ACCEPTED` or `REJECTED` |
| `check-smt2` | `artifact`, `timeout_ms` (integer 1–60,000), `solver_version` (numeric version), `expected_status` | Actual worker Z3 solver version and `SAT` or `UNSAT` must match |

Each artifact object contains precisely `path` and lowercase hex
`sha256`. All files and bundle paths are relative to the caller's trusted
local `--root`. Absolute paths, empty components, dot components, parent
traversal, colon, backslash, symlinks below the root, and nonregular inputs
are disallowed. The plan itself is a caller-selected regular file outside
or inside that root. The CLI requires `--plan-sha256` for its exact raw bytes
(including whitespace). It never takes the expected pin from a plan.

Every explicit plan input path and pin is preflighted before backend
execution. Existing check routines read artifacts again and validate their
actual pins; the bundle validator checks its manifest's evidence paths and
hashes during the bundle step. The plan does not add custom schema
paths, projection code, scripts, URLs, network fetches, dependency installs
or arbitrary commands. Steps do not reference or generate other steps'
inputs. SMT `UNKNOWN` is excluded because it is not a deterministic saved
replay outcome; the standalone check still exposes actual `UNKNOWN`.

## Output and replay

`AXIOM-CHECK-PLAN-RESULT/0.1` contains the exact plan digest, plan ID, the
status `ALL_EXPECTATIONS_MET`, and the ordered array of
`{"id": ..., "envelope": ...}` entries. Each envelope is the actual
[local check result](LOCAL_CHECK_0.1.md) and is validated with its own
strict schema and cross-field checks. Outer `claim_outcome` is null;
`truth_established`, `producer_authenticated` and
`canonical_promotion_authorized` are all false.

Exit 0 means every check and supplied expectation matched. Exit 2 with
empty stdout means invalid input, a mismatching expectation, a missing
optional backend, or an unsuccessful saved-report comparison. A diagnostic
identifies the failing step when possible. No partial success report is
issued when a later step fails. A saved report is untrusted;
`--compare-report` reruns the whole pinned plan and compares all fields,
including step order, outcomes and input hashes. No signature or producer
authentication is inferred.

Plans are limited to 256 KiB; ordinary explicit input and saved-report
files are limited to 16 MiB and the SMT backend has its existing 1 MB
input and per-worker runtime limits. The bundle validator streams evidence
files. The 8-step limit does not give a global execution deadline. Use
controlled local, immutable inputs: this is not a concurrent-filesystem
security boundary, hostile-input sandbox, remote service, proof certificate
for SMT, or verified statement-to-claim translation.

## Acceptance criteria beyond this local prototype

The implementation has advanced since plan 0.1. The table distinguishes observed, currently supported local capability from remaining research and deployment acceptance. It is not a percentage-complete estimate.

| Goal | Implemented and exercised locally | Remaining evidence required |
| --- | --- | --- |
| Typed claim specification and IR | Bounded finite integer/rational/nonlinear polynomial grids; symbolic identities, domain-restricted rational-function identities, exact affine implications, propositional resolution, rational matrix rank, linear system and complete affine solution basis, with independently checked proof/refutation and bounded exact evidence synthesis; sufficient interval and bivariate rectangle nonnegativity; independent exact certificates; explicit NOAA annual and Palmer sample mean mappings, literal NOEMA quantity bridge | General typed assumptions and claim semantics beyond these supported languages; independently reviewed translations, explicit rejection of ambiguity and unsupported operations; roundtrip and negation checks for each new mapping |
| Orchestration | Plans 0.1–0.7 with pinned local inputs, dependency-aware explicit status gates, NOT_RUN and partial execution, fresh mixed plan replay and source-bound preflight even for skipped steps; 0.7 actually runs independent formal evidence verifiers and separately labeled bounded checks; separate original-source affine decisive bundle verifier available for direct CLI, not an additional plan step | Broader typed inter-step artifacts and methods (including independently runnable formal backends); fail-closed provenance and resource/authorization rules for production orchestration |
| Formal backends | Actual local optional Z3 formula execution and archive replay; independent bounded propositional resolution evidence kernel and bounded exact proof/witness synthesis; exact mathematical methods/certificates; actual pinned Lean comparator trusted-example CI and Library importer roundtrip, historical archive metadata/digest recheck | Fresh isolated Lean kernel replay in a supported environment: nested sandbox namespace restrictions blocked the tested CI attempt, no fallback accepted. Actual pinned AnTT/Rocq toolchains, real accepted/rejected/inconclusive inputs, evidence and independent replay not yet implemented |
| Consumer integration | Actual Library exact archive replay, reviewed NOAA/Palmer typed evidence and local mixed workflow receipts; explicitly noncanonical candidate association; literal NOEMA bridge | Broader interchange and cross-system schema/version tests; independent scientific interpretation and reviewed admissions, never automatic truth |
| User access | Installed local profile catalog, pinned format identification, actual fixed-fixture doctor checks and native CLI quickstarts; bounded token-controlled loopback API v1 for explicit resolution/linear evidence, v2 for four independent certificate verifiers and v3 for literal NOAA/Palmer source mappings, with actual native client parity and immutable earlier response bytes; 42 entrypoints, 51 schemas and 4 unschematized known formats | Independent user trials; production interface/service with accessibility, operational reliability and meaningful workflow feedback |
| Trusted service | Controlled local process and bounded loopback-only token access with independent digest checks; declared producer metadata only | Separate authenticated producers/owners, signed provenance and key policy, isolated resource limits and authorization, negative tenant/security/integrity tests and a deployable service |
| Scientific interpretation | Backend-scoped results, exact dataset arithmetic for pinned source subsets, explicit assumptions and counterexamples; no canonical approval | Independently reviewed claim-to-formula/data translation, artifact origin, assumptions, sampling and analysis; preserve uncertainty, disagreements and unresolved review |

See the [acceptance and release status](ACCEPTANCE_AND_RELEASE_STATUS.md) for actual exact merged CI and fresh independently rerun source/native workflows, current release inventory and blockers. Passing local tests or diagnostic fixtures alone is not completion of these broader goals. No universal scientific verification, authentication or production service is asserted.
