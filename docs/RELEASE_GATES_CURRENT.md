# Current AXIOM release gates

**Reviewed source:** `84558e13e955c5fe3a8736502d36ba76563db21d` · tree `4344dd016854bce1dda17dd2da52d4516f167f3d` (merged #74, 26 December 2026 UTC). This is a bounded release-readiness review of that exact source and its actual GitHub CI, not a release announcement, legal determination, vulnerability assessment or scientific peer review. The previous [acceptance crosswalk](ACCEPTANCE_AND_RELEASE_STATUS.md) remains the historical detailed audit of #69 and includes real source, formal and integration replays.

## What can be used now

AXIOM is a working controlled local research toolkit. It exposes explicit typed verification methods and evidence limits. It is not a universal proof engine or public production service. This reviewed source is publicly visible but **no project-wide license has been assigned**; do not infer permission to redistribute from visibility. The owner must resolve project rights and the separate source/dependency terms before a public release or distribution policy is announced.

The owner's authorized development checkout can be exercised on CPython 3.12 (the tested CI version). Use an isolated environment, the reviewed revision, and separately reviewed dependencies; the source currently declares Python >=3.10 but the full supported-version matrix has not been executed. These are instructions for an authorized development run, not an instruction to install or publish automatically:

```sh
git clone https://github.com/e-gnatakis/AXIOM.git
cd AXIOM
git checkout --detach 84558e13e955c5fe3a8736502d36ba76563db21d
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install .
axiom profiles --json
axiom doctor --smoke --json
axiom-validate examples/minimal
```

The optional Z3 extra uses `python -m pip install '.[z3]'`. Dependency resolution may access the package index unless an appropriate reviewed local cache is used; this command is **not** a reproducible installation lock. The CI package is version `0.1.0`. No published wheel or source distribution was verified, and the repository does not have a publishing workflow or remote tags at this review. Read [installation/discovery](CLI_DISCOVERY_0.1.md) for wheel target behavior and diagnostic limitations; the current fixed smoke checks do not exercise every method. The module interfaces below are newer explicit local workflows, not extra console entrypoints counted by the catalog.

## Actual current verification evidence

Exact merged-source [AXIOM validation run 51908987372](https://github.com/e-gnatakis/AXIOM/actions/runs/51908987372) succeeded for both Ubuntu 26.04/Python 3.12 jobs. The actual CI logs record:

| Job | Actual test result | Wheel-installed diagnostics |
|---|---|---|
| [160489628768](https://github.com/e-gnatakis/AXIOM/actions/runs/51908987372/job/160489628768), base | 348 run; 342 pass, 6 skips | 42 entrypoints/51 packaged schemas matched; 13 fixed smoke passed, 1 optional unavailable |
| [160489629076](https://github.com/e-gnatakis/AXIOM/actions/runs/51908987372/job/160489629076), Z3 | 356 run; 353 pass, 3 skips | 42 entrypoints/51 packaged schemas matched; 14 fixed smoke passed including optional Z3 |

Both built a wheel and installed it to the CI target directory. The diagnostic results explicitly report `all_profiles_executed=false`; these are actual bounded test/smoke results, not complete security or independent-user validation. Exact merged-source [Lean comparator run 51908987407](https://github.com/e-gnatakis/AXIOM/actions/runs/51908987407), [job 160489628854](https://github.com/e-gnatakis/AXIOM/actions/runs/51908987407/job/160489628854), also succeeded, recorded Lean 4.37.0 and actual custom-axiom rejection (adapter exit 1), separate from the blocked [fresh nested isolated archive rerun #36](https://github.com/e-gnatakis/AXIOM/pull/36). Do not count historical archive digest checks or skipped kernel stages as a fresh archive proof.

The same three exact CI job logs each reported creation of `axiom_verification-0.1.0-py3-none-any.whl` (244,454 bytes) with **different** SHA-256 values:

| Build log | Reported wheel SHA-256 |
|---|---|
| Base 160489628768 | `510f7a564eb55e38a87f80f5355a413cd44295279db1e11ee80223da93343af7` |
| Z3 160489629076 | `c4eb42890dd8b6aac36f8771a2e243c79d40e207086059379efaa3da0fce0a4f` |
| Lean comparator 160489628854 | `34ddb01ae3ef2a11e5769687253b55a7c9db7a96904818c043c5107643ede314` |

These are actual build-log observations, not independently rehashed retained wheel bytes, a signature, or a verified published artifact. The differing reported hashes demonstrate that reproducible identical wheel bytes are **not established**; the cause of the differences was not investigated here.

### Bounded build metadata normalization

The existing routine validation `Build wheel` and Lean comparator `Install AXIOM` steps now explicitly request `SOURCE_DATE_EPOCH=315532800`, a fixed ZIP-valid UTC timestamp (1980-01-01), not an assertion about source history. The setup, commands, dependency ranges, build isolation, test suite and Lean sandbox are unchanged. Inspection of the already installed local wheel-builder source (setuptools 84.2.1 / wheel 0.48.0, `wheel.wheelfile.get_zipinfo_datetime`) established that these versions honor the variable as a ZIP-entry timestamp override; actual isolated CI build-tool versions were not recorded. Differing earlier build times were a plausible contributor, not a proven cause. Compare the three ordinary wheel hash log observations of the exact changed revision before drawing any conclusion about this setting. Even identical log hashes would establish only a matching logged build result in that bounded CI, not verified retained artifact bytes, independently reproducible builds, a dependency lock or a release.

### Bounded build requirement advisory review

On 26 December 2026 UTC, the public [GitHub global advisory API](https://docs.github.com/en/rest/security-advisories/global-advisories?apiVersion=2022-11-28) was queried using exact `package@version` filters, `ecosystem=pip`, separately for reviewed, unreviewed and malware records. The seven actual ordinary CI install-log versions listed in the historical gate below returned empty arrays in all three categories. The latest merged #76 CI base/Z3 jobs [160500556000](https://github.com/e-gnatakis/AXIOM/actions/runs/51912420297/job/160500556000) and [160500556213](https://github.com/e-gnatakis/AXIOM/actions/runs/51912420297/job/160500556213) recorded the same runtime versions, but only reported that isolated build dependencies were installed; the exact isolated build-tool version was not captured.

The exact known historical positive control `setuptools@69.0.0` returned the following reviewed advisories; this demonstrates the query's ability to return an affected exact version and exposes a gap in the previous declared minimum, not proof that the CI installed an affected version:

| Advisory | Declared affected versions | First patched version |
|---|---|---|
| [GHSA-cx63-2mw6-8hw5 / CVE-2024-6345](https://github.com/advisories/GHSA-cx63-2mw6-8hw5) | <70.0.0 | 70.0.0 |
| [GHSA-5rjg-fvgr-3xxf / CVE-2025-47273](https://github.com/advisories/GHSA-5rjg-fvgr-3xxf) | <78.1.1 | 78.1.1 |
| [GHSA-h35f-9h28-mq5c / CVE-2026-59890](https://github.com/advisories/GHSA-h35f-9h28-mq5c) | <83.0.0 | 83.0.0 |
| [GHSA-xmj3-9gf7-h52w](https://github.com/advisories/GHSA-xmj3-9gf7-h52w) | >=38.2.2, <84.1.0 | 84.1.0 |

The original `setuptools>=69` range permitted affected versions. The current declaration therefore raises **only** this build-tool floor to `setuptools>=84.1.0` (the highest first-patched version above). Exact official [84.1.0 metadata](https://pypi.org/pypi/setuptools/84.1.0/json) and [84.2.1 metadata](https://pypi.org/pypi/setuptools/84.2.1/json) both declare Requires-Python `>=3.10`, non-yanked release artifacts, and an empty PyPI vulnerabilities array; both exact versions also returned empty arrays from the GitHub reviewed/unreviewed/malware queries. This preserves AXIOM's declared compatibility, not actual execution on Python 3.10. Neither these queries nor the floor constrain every future release, native library, OS package, build dependency or transitive artifact; they are not a full security audit or an assertion of zero vulnerabilities. The historical #71 machine-readable observation remains byte-unchanged; its old `pyproject.toml` digest is reconstructed from the current declaration by reversing exactly this one approved lower-bound change. No lock, unrelated dependency update, new process/test or workflow build command, scanner, install or deployment was performed for this change in the local audit. Existing routine CI must independently verify the candidate.

Recent actual workflows beyond the historical #69 audit (reproduced in focused in-process checks and independently reviewed before merge):

- [NOEMA CNF report replay](NOEMA_CNF_REPLAY_0.1.md) #72: stable public native/JSON normalized carrier equality, three native independent propositional replays (proof, refutation, failed-proof INCONCLUSIVE), exact output SHA `eecc64daf955b12bc1206694782f3165b7dd9e375e840e0cf02eff09fe56cf7b`. The AXIOM receiver consumes bound JSON, not the native codec itself. No authenticated actor or scientific truth.
- [CODATA displayed rounding](ROUNDING_QUOTIENT_0.1.md) #73: published numeric-row interval overlap and deliberate synthetic disjoint/refutation; three actual reports. Source table not rechecked because the previously retrieved raw file is no longer available; no raw table is redistributed or fetched by this checker. No uncertainty/covariance significance, measurement replication or science inference.
- [Palmer flipper sample](PALMER_FLIPPER_SAMPLE_0.1.md) #74: exact fixed original 344 rows, 342 included, 9 included missing-sex rows; six actual rational sample mean/contrast checks accepted and deliberately shifted contrast refuted. Not body-mass complete case, population inference or causal conclusion.

The actual Library integrations and NOEMA efficiency evaluations are separately versioned projects; they should link only to their own verified immutable artifacts, not infer completion from an AXIOM report. Scientific review and canonical admission remain separate.

## Before calling this a public research software release

| Gate | Actual current evidence | Concrete completion criterion |
|---|---|---|
| Project license and source terms | Public repository metadata, no tracked LICENSE/COPYING/NOTICE, project metadata does not declare a license; README states pending. Source-specific adoption register and cited data terms are not rights determinations. | Owner selects and approves licensing with applicable contribution/third-party rights review; add the exact license and attribution/notice rules only after that decision. |
| Dependency and build provenance | At reviewed #74, `pyproject.toml` SHA `4c17e6f9a8528fc319829e9b0c16b4b1547cc6e0903d12f9d79838ba82ad4bb7`, base `jsonschema>=4.23,<5`, optional `z3-solver>=4.13,<5`, build `setuptools>=69` and wheel. The later scoped advisory review above raises only the setuptools lower bound; still ranges, not fully pinned. Existing [dependency observation documentation](DEPENDENCY_OBSERVATION_0.1.md) describes the [machine-readable JSON observation](../release/dependency-observation-0.1.json) SHA `5bd2e95de01a22f23c614573ac9a269ee85877286fd0dcb7d94793b97e5285c9`, a partial historical metadata inventory, not standard complete SBOM or a lock. The reviewed #74 CI install log versions match its separate CI observations: attrs26.1.0, jsonschema4.26.0, specifications2025.9.1, referencing0.37.0, rpds-py2026.12.2, typing-extensions4.16.0, optional Z3 4.16.0.0. The historical *local* rpds-py version differs; do not attribute its metadata to CI's version. | Review exact runtime, optional, native and build provenance and verified artifact hashes; install/build from reviewed environment-specific locked artifacts; produce a complete reviewed SBOM/attestation and compare independent builds. |
| Versioned distribution | GitHub exact CI builds and installs a wheel; current remote tag listing is empty. No release publishing workflow, retained release artifact attestation or published distribution verified. The CI logs record different unverified wheel build hashes (above), so reproducible build is not established. | After licensing and reproducibility/security gates, approve reviewed version/tag, retain exact source/wheel checksums and test an independently obtained artifact. No auto-publication. |
| Security and portability | CI workflows only `ci.yml` and `lean-comparator.yml`; existing tests include malformed evidence, fixed local API and scoped bounds. Pinned action Git refs and Lean toolchain; no tracked vulnerability scan/security workflow or authenticated release artifact. Current CI only Ubuntu 26.04/Python 3.12; Python >=3.10 declared, other versions/OS not confirmed. | Use a reviewed current vulnerability source/scanner and fix or explicitly disposition findings; perform independent security review and actual interpreter/OS matrix agreed with supported claims. Test resource/hostile input boundaries without weakening sandbox. No assertion of zero vulnerabilities. |
| Secure archive execution and broader backends | Existing reviewed Lean comparator works for pinned trusted fixture; #36 fresh nested archive rerun actually blocked on nested namespace permissions (all kernel stages skipped); no weaker fallback. AnTT and Rocq not implemented. | Run exact isolated archive workflow only in an authorized environment supporting required isolation, then independently verify valid/negative actual kernel outcomes. Design/review further backends only with meaningful capability need. |
| Broader scientific and product acceptance | Actual closed typed local proof/replay methods, exact data mappings, local token loopback versions v1–v3; NOEMA/Library candidate exchanges. No universal semantics, scientific adjudication, canonical approval, public authenticated multi-tenant deployment or independent scientific/user acceptance. | Separate external scientific or domain review and human usability trials; explicit claim semantics for further supported methods; independently reviewed authorization, privacy, security and deployment gates before any public service. |

**Priority:** Preserve the actual controlled local verification implementation. The next release work requires an owner license decision, independently reviewed reproducible build/dependency/security evidence, and a real supported-version matrix. Do not substitute extra mathematical profiles, a new wrapper or passing existing tests for these release criteria. No new dependency installation, scanner, process-launch test, fresh Lean archive run, public release, license assignment or external deployment was performed by this review.

## Later limited original-material license decision

The owner-approved [phase-1 license scope](../LICENSE-SCOPE.md) identifies 59 original implementation/schema files and four original documentation files at exact source-version blob hashes. The Apache-2.0 and CC BY 4.0 grants become effective only when the scope proposal is merged to `main`; original executable snippets in listed documentation use Apache-2.0. All other material is expressly excluded from this new grant. The earlier historical observations above remain unchanged: the project-wide license, rights in remaining material, complete third-party/dependency notice review, package distribution and other release gates remain pending. No license grant is inferred for an entire wheel, evidence corpus, brand or other unlisted content.

## Later bounded private build observation

The [CPython 3.12 Linux x86_64 private build observation](../release/cpython312-linux-x86_64/README.md) records exact downloaded artifact hashes, separate target-specific builder/base receiver locks, two actual byte-identical wheel builds of merged #87, and an installed native receipt replay. It supersedes the older wheel-hash discrepancy only for that bounded source/environment; project-wide license, broader compatibility, security, independent distribution and release gates remain open. No wheel is published or retained here, and the optional Z3 lock variant was not installed in that private observation.

## Additional narrow interpreter target

The [CPython 3.11 installed base smoke](../release/cpython311-linux-x86_64/README.md) defines one additional exact target and its distinct compatible runtime lock. Consult its actual ordinary CI job before reporting success. Python 3.10 is NOT_RUN in this target, and upstream security support of 3.10 has ended. The declared minimum Python version and broader release/support policy remain unchanged pending a separate owner decision.
