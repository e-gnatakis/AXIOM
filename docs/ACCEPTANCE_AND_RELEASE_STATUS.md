# AXIOM acceptance and release status

**Audited:** 2026-12-26 UTC · **Source revision:** `74bee4ef592f15a0f480b071bbdd8b8ba3519d34` (merged #69, tree `e7cfd130a239ba1206e67d232cbd82a5284b0ad3`). This is a scope and evidence crosswalk, not a percent-complete estimate or a release announcement. The [current release gates](RELEASE_GATES_CURRENT.md) record the newer #74 exact CI, additional actual workflows and actionable release decisions without overwriting the historical evidence below.

## What can be used today?

AXIOM is a working **controlled local research verification toolkit** for the explicitly supported exact claim contracts. It can check actual evidence, produce scoped refutations or nonproofs, synthesize and independently validate some exact mathematical certificates, replay pinned archives, and let a separate reader independently check a decisive source-bound proof bundle. The broader ambition of a general scientific verification infrastructure is not complete. A local mathematical proof of an explicit assertion does not authenticate a source, verify an experiment's measurements, establish a natural-language claim, or approve publication in a knowledge registry.

| Acceptance goal | Observed capability at this revision | Remaining acceptance condition / status |
| --- | --- | --- |
| Typed claim specification and IR | Strict versioned Claim Bundle; finite integer/rational/nonlinear grids; symbolic identities and domain-restricted rational-function identities; sufficient interval and bivariate rectangle nonnegativity with independent certificates; bounded linear implication, propositional resolution, rational matrix rank, linear-system consistency/inconsistency/uniqueness, exact affine solution-basis checks and independently reverified synthesis; literal NOAA/Palmer and NOEMA mappings. | **Working within supported profiles. General semantics open.** Need reviewed translations, explicit assumptions, units and uncertainty across additional domains, unsupported-operation rejection, negation/roundtrip checks and independent reviewer evidence. No arbitrary natural-language interpreter. |
| Orchestration and source binding | Plans 0.1–0.7 with explicit reviewed local method, input pins and expected states, dependency gates and NOT_RUN, fresh saved-report replay; source-bound preflight even for declared skipped steps; 0.7 actual independent formal checks. Exact original-source affine bundle replay is available separately. | **Bounded local workflow working.** Rank/system/affine direct methods and synthesis/bundle verifier are not additional plan 0.7 step types or HTTP routes. No arbitrary inter-step execution, general pipeline or production orchestration. Future expansion needs typed artifacts, provenance/resource authorization and adversarial checks. |
| Formal backends | Native exact arithmetic and certificate checks; actual optional Z3 formula execution and saved SAT/UNSAT replay; actual pinned Lean 4.37.0 comparator accepts reviewed valid challenge and rejects custom axiom in CI, plus Library importer roundtrip and historical archived metadata/digest recheck. | **Scoped checks working.** Separate fresh isolated live archive replay [#36](https://github.com/e-gnatakis/AXIOM/pull/36) is blocked: tested nested bubblewrap namespace creation denied, all kernel stages skipped in that attempt; no weakened sandbox accepted. AnTT and Rocq not implemented. Do not equate historical archive recheck with fresh kernel execution. |
| User access | 42 console commands, 51 packaged schemas and 4 known unschematized format identifiers; fixed local doctor; bounded token-controlled loopback v1 resolution/linear evidence, v2 four independent certificate verifiers, v3 two fixed empirical source-mapping profiles; real strict raw HTTP and native parity tests. Exact affine synthesis and standalone receiver bundle verification are local CLI/Python workflows. | **Local controlled interface working.** Existing installed wheel diagnostics execute the 13 fixed base smoke cases plus optional Z3, not all 42 entrypoints. Newer profiles tested native and direct in-process CLI, not new installed process-launch tests. Need independent user trials, accessibility/operability and production interface; the loopback service is not safe to expose as a public multi-tenant API. |
| Scientific source interpretation | Actual NOAA published annual aggregate difference and Palmer complete-case observed sample mass difference from pinned raw published CSVs; exact normalized NOEMA literal source association; scope-specific refutations, source workflow replay and Library archive integration. | **Only these literal mappings.** Published aggregate arithmetic is not original raw-measurement reproduction, causality, population inference or uncertainty validation. Need independent claim-to-statement/source review, assumptions, sampling, uncertainty and disagreements. No automatic scientific truth. |
| Consumer integration | Library source-bound NOAA/Palmer and mixed workflow receipts, literal reported NOEMA quantity association, independently checked formal identity/interval/box candidate CVRs. Current AXIOM decisive affine bundle can be verified against original system by a separate reader, independently of synthesis. | **Some actual cross-project integrations.** No rank/system/affine bundle import in Library is verified yet. Keep candidate evidence separate from reviewed canonical admission. No universal evidence registry or automatic cross-project authority. |
| Trusted production verification service | Fixed loopback token and bounds, caller-reviewed digests, explicit unauthenticated producer status. | **Not implemented.** Separate trusted producer identities, signing and owner/key policy, tenant authorization/isolation, OS hard resource bounds and secure deployment, rate/abuse controls and operational monitoring, real negative tenant/security/integrity tests and independent production review required. No hosted endpoint or public production availability claimed. |

## Exact observed verification evidence

### Existing CI, including real wheel/Lean execution

The exact merged source's [AXIOM validation workflow 51903843920](https://github.com/e-gnatakis/AXIOM/actions/runs/51903843920) completed successfully. The two jobs ran on Ubuntu 26.04, Python 3.12, base install and optional Z3 respectively:

| Job | Actual test result | Actual installed wheel result |
| --- | --- | --- |
| [Base 160473284828](https://github.com/e-gnatakis/AXIOM/actions/runs/51903843920/job/160473284828) | 330 tests, 324 passed / 6 skips | metadata matched 42 entrypoints and 51 schemas, 13 fixed smoke passed, 1 optional Z3 case unavailable |
| [Z3 160473284474](https://github.com/e-gnatakis/AXIOM/actions/runs/51903843920/job/160473284474) | 338 tests, 335 passed / 3 skips | metadata matched 42 entrypoints and 51 schemas, 14 fixed smoke passed including actual optional UNSAT check |

Both built a wheel, installed it in the CI target directory, confirmed packaged schemas and ran installed `axiom profiles` and `axiom doctor --smoke`. The doctor explicitly reports `all_profiles_executed=false`. The previous exact #69 candidate tree also passed [validation 51903586059](https://github.com/e-gnatakis/AXIOM/actions/runs/51903586059) and [Lean comparator 51903586069](https://github.com/e-gnatakis/AXIOM/actions/runs/51903586069); an independent scoped code review preceded merge. This is separate internal evaluation and independent proof replay, not an external provider/peer-review validation.

The exact merged source's [Lean integration workflow 51903843907](https://github.com/e-gnatakis/AXIOM/actions/runs/51903843907) [comparator job 160473284520](https://github.com/e-gnatakis/AXIOM/actions/runs/51903843907/job/160473284520) completed: asserted and installed pinned Lean 4.37.0, installed bubblewrap, generated a Lake manifest, accepted a valid theorem with paranoid checkers, rejected a custom axiom (observed adapter exit 1), round-tripped both reports through pinned Library importer and performed the archived EXP-020-E project digest recheck. That is actual separate comparator CI, **not** a passed fresh nested isolated archive replay #36. The latter remains blocked, not counted as proof execution.

### New direct in-process audit replays (this revision)

The following checks were rerun during this audit with both `subprocess.Popen` and `subprocess.run` blocked. Actual native methods ran directly, against owned pinned fixtures, and matched independent historic expected raw report pins. No external process, new dependency installation, fresh Lean archive kernel, or 0.1 SMT worker replay was executed in this audit. Actual Z3/Lean evidence is the existing CI above. All 33 existing v1/v2/v3 live loopback native parity/framing/authentication tests also passed in-process (15+9+9), with process launches forbidden. That does not establish a public service or separately launched installed API.

The source-bound and receipt checks used Library revision `e722fe95584f1a84656f845a883863a0e711c633`, whose literal archive/source/report bytes match the independently fixed pins in the original AXIOM examples.

| Actual replay | Result | Exact resulting report SHA-256 |
| --- | --- | --- |
| NOAA+Palmer source-bound complete | 6 mapped, 6 executed, 0 NOT_RUN, exit 0 | `1554c9243416ddc23f9421e5ce3aced7e6994579e080ed9e77696eed556867c5` |
| NOAA+Palmer source-bound blocked | 6 mapped, 5 executed, 1 NOT_RUN, exit 1 | `216734f2295d94e287e11731a9701f43f0a93e44b1cffc4b41047a13cf13e141` |
| Complete mixed receipt verify | CONSISTENT, 6 executed, plan exit 0 | `36b4c8f3a7e04503fbae58d7a4d291f7f4488e361bc5a8d655d220c5443dc4b3` |
| Blocked mixed receipt verify | CONSISTENT, 5 executed, 1 NOT_RUN, plan exit 1 | `7f5c30f4f59c465c624ef50c4618346cd1bef7981712fc7f9e63f703117ec5b8` |
| Formal plan 0.7 complete | ALL_EXPECTATIONS_MET, 8 executed | `75f710805f903344a47b714be048cdcc91fefa9215497319392474c5a6d3cbe9` |
| Formal plan 0.7 blocked | COMPLETED_WITH_NOT_RUN, 5 executed, 3 NOT_RUN | `748c51dd4503defbe6d151e4957e4fbd9de62840cc3484e1c4316a7c02b70dae` |
| Literal NOEMA Palmer | ACCEPTED, exact 49250/73 g, typed claim/source/archived assertion match | `52f2eddf62a7312fd81c192c98c424703748942e79080bebef98b9ccf7890459` |
| Literal NOEMA NOAA | ACCEPTED, 26939/500 ppm = 53878 millippm exactly | `86a49b84202b5eaf8e53116c3c28781d5c17b60bc7969351cede6e87b4e0a8fe` |
| Original-source affine bundle, nullity 2 / claimed UNIQUE | VERIFIED_DECISIVE_BUNDLE; BASIS_VERIFIED; original claim REJECTED | `300599cb2b70d510a62348f53e604dcd49e973fc79a0a1f2558990a15869cfd5` |
| Original-source dual bundle | VERIFIED_DECISIVE_BUNDLE; INCONSISTENT_VERIFIED; original claim ACCEPTED | `202337af8fd47b5b21d29a7d1d8c2b7ac6f36aeef55b453000ad29ab06e6db74` |
| Independently authored alternate valid affine basis | VERIFIED_DECISIVE_BUNDLE; BASIS_VERIFIED; original claim ACCEPTED | `41240bc5bf7a3a61f4ce28f8ea3beac44a432abc7f42819c4c04f5a9a485a645` |

The two receipt raw hashes are `a56dbc3a73da1e0ed73e07dc745a32fcb2c20c9a62eef1a2db7e5deba8e468c2` and `610f130fd7c88cd9e5b291a48ba7fa979341829b9e2f277ac78197dfef5eefbe`. See [source-bound workflow](SOURCE_BOUND_PLAN_0.1.md), [plan receipt](PLAN_RECEIPT_0.1.md), [formal plan](CHECK_PLAN_0.7.md), [literal bridge](NOEMA_QUANTITY_BRIDGE_0.1.md) and [affine bundle](AFFINE_BUNDLE_0.1.md) for all input pins/commands. In this audit the NOEMA Palmer normalized bytes were taken directly from public NOEMA revision `8aedb8acb75c5f14256f22d388f7bb84249efcfd` (SHA-256 `f8568e2a3b620794d97d3e25e103bfe908e1505061c5d33e882bdff57dd79e2b`), matching the archived literal declaration; NOAA uses the separately authored normalized projection. Both actual AXIOM mappings ran. No fresh NOEMA decoder execution is asserted.

All six older pure plan reports also matched exactly (0.2–0.6); formal 0.7 variants above make eight pure historical plan byte checks. The old 0.1 SMT worker requires a subprocess and was not in this direct audit.

| Plan | Exact report SHA-256 |
| --- | --- |
| 0.2 | `79535cdbbdcf49442ca7455797fb371f1830dcb9b57537b5bf79a9042a802be2` |
| 0.3 | `a386690216eb28237790f1277e9e92520ed71c5280051c77de94bca9571ace19` |
| 0.4 | `4e2aea78bd08a56599a3a2da2f75f70f721e0069d6a3363fd3a201a31caf99e9` |
| 0.5 | `b58759f6ef9897400336cc4c76484bd357a5fdfbafced8ce5bd70e224d04fa2c` |
| 0.6 blocked | `5b1b295587f60b106fa633dac616d777a7fce13595dc6d9993d464b932c154b6` |
| 0.6 all executed | `e9aca813a6f6d3448782bb470370dce193ced6dfd2b61fbf1c8caa438040ba56` |

None of these report hashes establishes external source authorship; matching raw source/fixture pins and exact native outputs establish replay of the stated scoped check.

### Library integration boundary

These actual integrations are in the independently reviewed Library repository, not a claim that AXIOM invented the scientific facts or automatically admits them:

- Source-bound NOAA/Palmer workflow [Library #65](https://github.com/e-gnatakis/LibraryOfAlexandriAI/pull/65), merged `f7be2ba301744f615771ccee5737cc68a7435919`.
- Literal NOEMA quantity association [Library #66](https://github.com/e-gnatakis/LibraryOfAlexandriAI/pull/66), merged `ead91fbc64ee74de5e0f01ff5ab91086bb0e6106`.
- Classical formal identity, interval and box portable candidate CVRs [#68](https://github.com/e-gnatakis/LibraryOfAlexandriAI/pull/68) `2b43333d7ade6d871271303234c7cda4f7e2b36b`, [#70](https://github.com/e-gnatakis/LibraryOfAlexandriAI/pull/70) `c275c5057a227ec72a751824c996868b785d2f26`, [#73](https://github.com/e-gnatakis/LibraryOfAlexandriAI/pull/73) `89d53661ab0dca4589ee5434386d1af1826b0c3e`.

The Library integration review reported its latest reviewed main at `e4835c46e9d65a87d83de67baed30a7463fa0c5d`, with zero canonical verification records and no verified rank/system/affine bundle import. The actual raw replays above were on the explicitly stated matching older archive snapshot, not a claim to have rerun every current Library capability. The new affine bundle receiver is ready for a separate explicitly reviewed association, not already integrated. Candidate evidence remains candidate, regardless of valid formal proof scope.

## Release-readiness audit (separate from research functionality)

| Gate | Observed status | What is still needed before the relevant release |
| --- | --- | --- |
| Controlled local research use | Working scoped code, exact source revision, actual CI base/optional solver/wheel and explicit workflow evidence above. | Independent user walkthrough with reviewed installation and fixtures; repeat reproducible acceptance after changes. |
| Project license | **Pending.** No tracked project-wide LICENSE/COPYING/NOTICE at audited revision; README and adoption notes explicitly pending. | Owner selects and approves project licensing, reviews third-party/data attribution and obligations. Public repository alone is not an open-source distribution license. No new license is chosen by this audit. |
| Versioned distribution | Package metadata `axiom-verification` version `0.1.0`, CI builds wheel and verifies installed metadata; no tags in fetched repository and no publishing workflow. No public release artifact verified. | Choose reviewed release policy, tag exact approved revision, record wheel/source checksums and distribution process; separately verify any published artifact. |
| Reproducible dependency/supply chain | Package requires `jsonschema>=4.23,<5`; optional `z3-solver>=4.13,<5`; build `setuptools>=69` and wheel. CI action pins and Lean toolchain pin exist. A [scoped dependency observation](DEPENDENCY_OBSERVATION_0.1.md) now records exact local Python metadata and separate CI install-log versions, not a lock or complete SBOM. No tracked dependency lock, complete SBOM or release artifact attestation found. | Review exact runtime, optional and build dependency closure, locked/reproducible installation and license/SBOM inventory, verify artifact hashes. |
| Security and portability | Adversarial unit/loopback tests, pinned fixture replay. Only `.github/workflows/ci.yml` and `lean-comparator.yml` at revision; planned Trivy/security scan in adoption register not implemented. CI uses Ubuntu 26.04 / Python 3.12, base vs optional package install; metadata declares Python ≥3.10, no corresponding multi-version/OS matrix demonstrated. | Add reviewed dependency/security scanning and independent threat review, test supported Python/OS matrix or narrow declared support. No claim that passing tests is a security audit. |
| Trusted public service | Fixed loopback token with bounded raw framing and independent parity, no deployed public service. | Explicit owner/producer identity and key policy, authenticated tenant/service authorization, OS resource isolation, signed provenance, abuse limits, operational reliability and independent production security review. No deployment until appropriate owner decisions and controls. |
| General scientific verification | Scoped exact checks, source mapping and candidate Library integrations. | Reviewed translation and interpretation of claims, data origins, uncertainty and assumptions, broader proven formal backends and explicit admission policy. No automatic canonical promotion or universal mathematical/scientific truth. |

**Priorities:** (1) preserve the verified controlled local implementation and expose the exact examples to independent users; (2) obtain an owner-approved project license and reproducible release/dependency/security gates; (3) resolve isolated archive replay only in a genuinely supported secure environment, then decide whether additional formal backends are useful; (4) extend semantics and orchestration from actual reviewed use cases rather than count profiles; (5) consider production authentication/hosting only after explicit security, authorization and deployment gates. These are distinct acceptance goals, not an excuse to label an unmet broader goal as complete.
