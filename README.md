# AXIOM

![AXIOM — Universal Verification Infrastructure](assets/brand/axiom.svg)

**Make claims inspectable, checks reproducible, and conclusions explicit.**

AXIOM is a working controlled local research toolkit and a prototype for a broader independent verification layer for software, AI agents and scientific systems. It gives a verifier a common way to describe a claim, check the exact inputs, and produce a record another person or agent can inspect.

> Verification must be independent of the claimant. A successful check is not automatically scientific truth.

[Quickstart](#quickstart) · [Verification tools](#verification-tools) · [For agents and integrators](#for-agents-and-integrators) · [Project status](#project-status) · [Acceptance and release status](docs/ACCEPTANCE_AND_RELEASE_STATUS.md)

## Why AXIOM?

An AI agent can report that a program works, a theorem is proved, or two experiments agree. Those statements should not pass on confidence alone. AXIOM keeps the question, evidence, verification method, outcome and limitations separate.

![Claim bundle validation checks structure and evidence integrity](assets/brand/validation.svg)

| You provide | AXIOM can return |
| --- | --- |
| A claim bundle and evidence files | Structural validation and SHA-256 integrity checks |
| Two preserved sets of keyed bytes | Exact comparison and an independently replayable record |
| An encoded logical constraint | A scoped Z3 solver result |
| Bounded finite, symbolic or interval mathematics | Exact scoped checked result, counterexample, or explicit inconclusive outcome |
| An explicit rational linear system or complete affine basis | Independently checked particular/dual/rank/family evidence; automatic bounded certificate synthesis and receiver bundle replay |
| A pinned NOAA/Palmer source and explicit supported mapping | Exact source-derived assertion and arithmetic result, not scientific interpretation |
| A trusted Lean challenge and solution | A comparator result only with the separately required toolchain and working isolation |

Each method has a specific scope. AXIOM does not replace scientific peer review or grant trust in the submitter.

## Quickstart

Package metadata declares Python 3.10+. Ubuntu CI runs the base and optional Z3 test suites on CPython 3.12; a separate hash-locked CPython 3.11.18 Linux x86_64 base installation passed the 13 fixed native smoke checks and exact Longley receipt replay ([CI evidence](https://github.com/e-gnatakis/AXIOM/actions/runs/51934200583), [3.11 target notes](release/cpython311-linux-x86_64/README.md)). This does not establish a full 3.11 suite, Z3 on 3.11, or Python 3.10 compatibility. See the [3.12 target notes](release/cpython312-linux-x86_64/README.md) for the bounded private reproducible-build observation. Use an authorized local checkout. Install the base package (including JSON Schema validation) once; all checks below run locally without a network service. Package installation may need internet access unless the dependencies and build tools are already installed or available in a local wheel cache. The examples use a POSIX shell and a fresh temporary directory.

```sh
python -m pip install -e .
axiom profiles
axiom doctor --smoke
axiom-check validate-bundle examples/minimal
```

The first two commands discover installed methods and exercise a fixed, package-owned set of real local checks (including refutations and inconclusive outcomes). They do not execute your files or establish every backend's readiness. The final resulting JSON reports `VALIDATED` only for bundle structure, references and evidence SHA-256 integrity; it does not execute proofs.

If someone sends you a JSON artifact, independently review its exact SHA-256 pin first, then identify its declared format without running it:

```sh
axiom inspect examples/rational-function-identity/removable-pole.json \
  --input-sha256 b73c1aa7f14ef5ff89d88f88fe799317cc552d70efb26cba6422292f6d56ad4c
```

This reports candidate native tools and their requirements. Identification is **not** schema validation, proof or authorization. See the [installation and discovery guide](docs/CLI_DISCOVERY_0.1.md) for machine-readable catalog, diagnostics, fixture scope and offline wheel use.

### Compare and replay an actual example

The included [exact-pairs fixture](examples/exact-pairs/) contains two keyed observations. One differs. The expected-key manifest specifies which observations must be present, independently of their values.

```sh
work=$(mktemp -d)
axiom-exact-pairs run \
  examples/exact-pairs/reference.json examples/exact-pairs/candidate.json \
  --statement examples/exact-pairs/statement.txt --claim-id exact-fixture \
  --expected-count 2 --expected-keys examples/exact-pairs/expected-keys.json \
  --output-dir "$work/exact-output"

axiom-check replay-exact \
  examples/exact-pairs/reference.json examples/exact-pairs/candidate.json \
  --statement examples/exact-pairs/statement.txt --claim-id exact-fixture \
  --expected-count 2 --expected-keys examples/exact-pairs/expected-keys.json \
  --record "$work/exact-output/record.json" --report "$work/exact-output/report.json" \
  --expect-status REJECTED
```

Use a new output directory. The run writes `record.json` and `report.json`. The expected report is one match, one mismatch, first difference `sample:b` and status `REJECTED`. The router recheck returns `CONSISTENT`, with nested `consistent: true`, `expected_keyset_checked: true` and `recorded_status: REJECTED`. A successful replay of a rejection is not a successful equality claim.

See the [portable comparison and keyset binding contract](docs/COMMON_VERIFICATION_RECORD_0.1.md#portable-keyed-byte-comparison-and-offline-recheck).

### Check a formula and independently replay its saved result (optional Z3)

Install the optional solver. The example encodes an impossible pair of integer
constraints; the expected answer is `UNSAT`. Inspect the formula and calculate
its pin locally, rather than copying a digest from a received result.

```sh
python -m pip install -e '.[z3]'
smt=$(mktemp -d)
printf '(declare-const x Int) (assert (> x 4)) (assert (< x 0))\n' > "$smt/contradiction.smt2"
pin=$(python -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "$smt/contradiction.smt2")
version=$(python -c 'import z3; print(z3.get_version_string())')

axiom-check check-smt2 "$smt/contradiction.smt2" --input-sha256 "$pin" \
  --timeout-ms 1000 --expect-status UNSAT --expect-solver-version "$version" > "$smt/saved.json"

axiom-check check-smt2 "$smt/contradiction.smt2" --input-sha256 "$pin" \
  --timeout-ms 1000 --expect-status UNSAT --expect-solver-version "$version" \
  --compare-envelope "$smt/saved.json"
```

The second command recomputes the solver result and checks every saved envelope
field. For a received envelope, use an independently reviewed input pin,
expected solver version, timeout and status; never derive these from the
received JSON. A satisfiable formula can be checked the same way with
`--expect-status SAT`. A saved `UNKNOWN` result is deliberately ineligible
for replay. Matching results are not solver authentication or a proof certificate.

## What we have demonstrated

AXIOM was used to replay a real archived comparison of gravitational-wave background-control results in [LibraryOfAlexandriAI's EXP-019](https://github.com/e-gnatakis/LibraryOfAlexandriAI/tree/9551c6dd30ebd4df75df62bf25d87c44bd6f7ba7/experiments/exp019-replay).

| Preserved observations | Exact matches | Different |
| --- | ---: | ---: |
| Recorded Q-map SHA-256 digests | 18,400 | 0 |
| Binary64 correlation values | 2,710 | 24,890 |

A Q-map describes signal power across time and frequency; its SHA-256 digest is a recorded digital fingerprint. The correlation is a numerical measure of similarity between the two detector outputs. Both comparison results were reproduced with the merged AXIOM CLI using expected keys derived from the frozen sample design. The maximum absolute scalar discrepancy was about 1.44 × 10⁻¹⁵; its cause remains unresolved.

This matters because AXIOM preserves disagreement rather than silently rounding it away. The original Q-map arrays and detector strain were not regenerated by this replay. It is an exact comparison of preserved outputs, not a new physics result or scientific proof.

See the [bound-key replay handoff](https://github.com/e-gnatakis/LibraryOfAlexandriAI/blob/9551c6dd30ebd4df75df62bf25d87c44bd6f7ba7/experiments/exp019-replay/bound-key-handoff.json) for the recorded evidence and digests.

## Local verification API

The [local-only verification API](docs/LOCAL_VERIFICATION_API_0.1.md) runs the explicit propositional resolution and linear evidence methods on loopback with caller-supplied token access, pinned raw bytes and strict bounded HTTP framing. The native client independently rechecks exact result parity. The separate [v2 certificate API](docs/LOCAL_CERTIFICATE_API_0.2.md) adds four pure independent certificate checks while preserving v1 bytes and separating certificate validity from mathematical outcome. The [v3 source-mapping API](docs/LOCAL_SOURCE_API_0.3.md) recomputes two fixed published-data arithmetic mappings from caller-pinned CSV, mapping and assertion bytes, then checks the exact assertion, preserving v1 and v2. This is a working controlled local service, not a public authenticated multitenant deployment.

## Unified local entry point

Choose the method explicitly. All three return a structured
`AXIOM-LOCAL-CHECK/0.1` JSON envelope.

| Method | Input and successful result |
| --- | --- |
| `axiom-check validate-bundle` | Claim bundle directory → `VALIDATED` integrity |
| `axiom-check replay-exact` | Archived record, report, independently reviewed keyed inputs and expected keys → `CONSISTENT` replay |
| `axiom-check check-smt2` | Pinned local SMT-LIB formula, explicit solver timeout and expected status → `SAT`, `UNSAT` or `UNKNOWN` |

Both bundle and exact-pairs checks also support `--compare-envelope` with all
independent artifact pins; SMT saved comparison requires the explicit solver
version and a SAT/UNSAT expectation. See the [local check contract](docs/LOCAL_CHECK_0.1.md)
and [result schema](src/axiom/schemas/local-check-0.1.schema.json) for exact arguments
and fail-closed behavior. No method is inferred from a claim.

### Run a typed multi-check plan

With the [check plan](docs/CHECK_PLAN_0.1.md), choose multiple explicit checks
in one versioned JSON manifest and pin the manifest independently. A real
three-step example checks bundle integrity, replays a rejected exact comparison
and executes an integer SMT formula. Each result retains its own meaning; an
overall successful execution is not a claim-level truth judgement.
The [0.2 mixed-plan example](docs/CHECK_PLAN_0.2.md) also executes all three
finite assertion outcomes under independently pinned schema, claim and input
identity; older 0.1 plans and envelopes remain unchanged. The
[0.3 archive-replay example](docs/CHECK_PLAN_0.3.md) also reexecutes portable
finite CVRs with independently pinned records and reports, keeping recorded
acceptance, rejection and inconclusive outcomes separate from consistency. The
[0.4 mixed integer/rational archive example](docs/CHECK_PLAN_0.4.md) independently
reexecutes both types of portable CVRs while keeping legacy 0.1–0.3 formats.
The [0.5 polynomial archive plan](docs/CHECK_PLAN_0.5.md) adds actual bounded
nonlinear replay alongside representative integer and rational records, while
retaining the eight-step bound and previous formats. The [0.6 dependency plan](docs/CHECK_PLAN_0.6.md) runs only checks whose explicit prerequisite outcomes match, reports blocked checks as NOT_RUN, and distinguishes all-executed from partial completion. The [portable workflow receipt](docs/PLAN_RECEIPT_0.1.md) binds exact report/plan and artifact pins to a fresh local replay, including the actual NOAA and Palmer Library archive example. Receipt consistency is not scientific truth. The [0.7 formal evidence plan](docs/CHECK_PLAN_0.7.md) runs actual independent identity, interval, box and rational-function certificate verifiers, as well as exact linear evidence and separately labeled bounded box checks, with explicit dependency gates and raw archive replay. The actual Library-backed complete and blocked examples preserve certificate validity, rejection, inconclusive outcomes and NOT_RUN distinctly. The [source-bound workflow](docs/SOURCE_BOUND_PLAN_0.1.md) also independently recompiles every declared source assertion before any check runs, including an assertion whose backend is later NOT_RUN.

### Map a typed source claim to a backend assertion

The [literal NOEMA quantity bridge](docs/NOEMA_QUANTITY_BRIDGE_0.1.md) checks two exact reported normalized quantity profiles against pinned published source fields and independently rebuilds typed AXIOM claims before actual source arithmetic verification. It does not interpret arbitrary natural language or trust NOEMA certainty as acceptance.

The [annual aggregate mapping](docs/ANNUAL_MEAN_DIFFERENCE_0.1.md) recomputes exact period means from independently pinned published annual CSV data, compiles the corresponding integer assertion, compares its archived bytes, and executes the finite checker. No rounding or inferred scientific conclusion. The [Palmer complete-case sample mapping](docs/PALMER_SAMPLE_MASS_DIFFERENCE_0.1.md) derives exact rational mean contrasts directly from a pinned raw CSV with explicit species and missingness policy, then rechecks the archived assertions.

### Verify a propositional unsatisfiability proof

The [independent resolution kernel](docs/PROPOSITIONAL_RESOLUTION_0.1.md) checks explicit bounded CNF resolution steps to an actual empty clause, or directly evaluates a total satisfying assignment that refutes the UNSAT claim. Unlike relying only on a solver decision, it checks the proof evidence itself. It does not search for arbitrary proofs or claim a general logic solver. The [bounded propositional synthesis tool](docs/PROPOSITIONAL_RESOLUTION_SYNTHESIS_0.1.md) can discover a proof or reconstruct a total satisfying assignment by exact deterministic elimination in a narrower fragment; the independent kernel checks every decisive generated result.

### Verify exact implications under explicit assumptions

The [linear implication checker](docs/LINEAR_IMPLICATION_0.1.md) verifies a nonnegative rational combination of affine premises plus a feasible rational witness, or independently evaluates a genuine feasible counterexample. An absent, incorrect or incomplete proof is inconclusive; contradictory assumptions cannot create a vacuous acceptance. No automatic solver completeness or arbitrary claim translation. The [bounded exact synthesis tool](docs/LINEAR_SYNTHESIS_0.1.md) can also discover candidate combinations or counterexamples via exact elimination, but releases evidence only after the independent verifier rechecks it.

### Prove a bounded formal polynomial identity

For fractions of polynomials, the [exact rational-function identity checker](docs/RATIONAL_FUNCTION_IDENTITY_0.1.md) proves equality only where both original denominators are nonzero, or returns an exact defined counterexample. An empty common domain or exhausted bound produces INCONCLUSIVE, not a proof. It does not declare equal domains or remove poles. The [independent rational-function certificate](docs/RATIONAL_FUNCTION_IDENTITY_CERTIFICATE_0.1.md) checks coefficient maps and a defined witness using separate integer polynomial and exact integer-pair arithmetic.

The [symbolic identity checker](docs/POLYNOMIAL_IDENTITY_0.1.md) establishes coefficient equality over the formal polynomial ring Q[X], or constructs and independently evaluates a concrete counterexample. Unlike finite-grid enumeration, this proves equality for every rational substitution within its supported polynomial expression language; it is not a general theorem prover. The [portable algebraic certificate](docs/POLYNOMIAL_IDENTITY_CERTIFICATE_0.1.md) is verified by an independent integer common-denominator convolution algorithm and exact original-expression witness evaluation. A [portable formal verification record](docs/POLYNOMIAL_IDENTITY_RECORD_0.1.md) binds that independent execution to its exact certificate, assertion and report for noncanonical evidence exchange.

### Check exact polynomial nonnegativity over an interval

The [Bernstein interval checker](docs/POLYNOMIAL_NONNEGATIVITY_0.1.md) uses exact nonnegative coefficient bounds and dyadic subdivision to establish a sufficient proof on a whole closed rational interval. It rejects only with an independently evaluated negative rational witness; an unresolved bound remains INCONCLUSIVE. The [bivariate tensor Bernstein box checker](docs/BIVARIATE_NONNEGATIVITY_0.1.md) extends sufficient proofs to two-variable closed rational rectangles with exact binary dyadic cover validation. The [independent box certificate](docs/BIVARIATE_NONNEGATIVITY_CERTIFICATE_0.1.md) checks every tensor coefficient and directly reconstructs exact dyadic endpoints from a complete prefix partition, without the producer transform or splitter. A [portable bivariate formal CVR](docs/BIVARIATE_NONNEGATIVITY_RECORD_0.1.md) binds that independently verified whole-box evidence or exact refutation into a noncanonical archive, including the Library product-square demonstration. The [independent interval certificate](docs/NONNEGATIVITY_CERTIFICATE_0.1.md) checks every exact dyadic leaf directly from an integer-expanded polynomial, with no producer splitter, and verifies a negative witness by integer-pair AST evaluation. The [portable interval CVR](docs/NONNEGATIVITY_RECORD_0.1.md) binds that independent whole-interval proof or exact refutation into a noncanonical evidence archive.

### Verify a bounded typed mathematical assertion

[Finite assertion 0.1](docs/FINITE_ASSERTION_0.1.md) explicitly declares integer
domains, assumptions and a linear conclusion. The local checker exhausts up
to 10,000 assignments using exact arithmetic and returns a concrete
counterexample when the assertion fails. It never generalizes beyond those
domains or treats an empty applicable domain as accepted.

The [exact matrix rank checker](docs/MATRIX_RANK_0.1.md) verifies a nonzero minor and an exact rational factorization A=UV to establish both rank bounds on matrices up to 8×8. A valid certificate can establish or refute the explicitly claimed rank; absent, invalid or resource-limited evidence is inconclusive. The [bounded exact certificate synthesis tool](docs/RANK_SYNTHESIS_0.1.md) can construct the minor and factorization automatically, but publishes a certificate only after the independent checker verifies it. This is exact algebra, not numerical rank estimation.

The [exact linear-system checker](docs/LINEAR_SYSTEM_0.1.md) verifies explicit Ax=b consistency using a particular solution, inconsistency using a left dual witness, or uniqueness using a particular solution and an independent full-column-rank certificate. Two distinct exact solutions refute uniqueness. The [bounded exact system evidence synthesis tool](docs/SYSTEM_SYNTHESIS_0.1.md) constructs these witnesses automatically and publishes them only after independent verification. It does not claim a complete parametric solution family or approximate numerical rank.

The [exact affine solution-basis checker](docs/AFFINE_BASIS_0.1.md) verifies a supplied full solution family x=x₀+Nt over Q for a bounded explicit Ax=b. It independently checks the particular and each direction, plus independent rank certificates for A and N establishing the correct nullity and basis independence. Missing or failed certificates are not proof; a valid direct or rank refutation is distinct from nonproof. The [bounded affine synthesis tool](docs/AFFINE_SYNTHESIS_0.1.md) now constructs a complete family from the pinned original system and publishes a single verified bundle, or separately proves inconsistency, with the original claim disposition independent of the family outcome. The [standalone decisive bundle verifier](docs/AFFINE_BUNDLE_0.1.md) independently rechecks a received bundle against the original pinned A,b/claim and native proof, without rerunning synthesis or attributing producer execution.

## Verification tools

| Tool | Interface | Returned evidence and scope |
| --- | --- | --- |
| Decisive affine bundle recheck | `axiom-affine-bundle-verify` | Exact original source binding, actual independent family/dual proof and original claim disposition |
| Exact affine synthesis | `axiom-affine-synthesize` | Verified complete family or independently verified inconsistency, one decisive bundle |
| Exact linear-system or rank synthesis | `axiom-system-synthesize`, `axiom-rank-synthesize` | Actual independently reverified rational evidence, no artifact on nonproof |
| Exact rational affine basis | `axiom-affine-basis` | Direct particular/nullspace checks and independent rank/nullity establish or refute complete affine family |
| Exact rational linear system | `axiom-linear-system` | Particular or dual witness, two distinct solutions, or independent full-column-rank proof for uniqueness |
| Exact rational matrix rank | `axiom-matrix-rank` | Nonzero minor and exact factorization establish rank or refute claimed rank; bounded proof only |
| Finite portable record | `axiom-finite-record`, `axiom-check replay-finite-record` | Complete CVR export, independently pinned finite report/record replay |
| Polynomial portable record | `axiom-polynomial-record`, `axiom-check replay-polynomial-record` | Exact nonlinear report CVR export and independently pinned raw record/report replay |
| Finite polynomial grid | `axiom-polynomial-check` | Exact bounded nonlinear products/powers, rational counterexamples and saved-report replay |
| Rational portable record | `axiom-rational-record`, `axiom-check replay-rational-record` | Exact rational report CVR export and independently pinned raw record/report replay |
| Finite rational grid | `axiom-rational-check` | Exact rational grid enumeration, weighted bounds and rational counterexamples |
| Finite integer assertion | `axiom-finite-check`, `axiom-check check-finite` | Exact bounded exhaustive check and counterexample with saved-report replay |
| Local multi-check plan | `axiom-plan` | Ordered, independently pinned local checks with full saved-report replay; no arbitrary commands |
| Claim validator | `axiom-validate` | Structure, references and evidence integrity; no theorem execution |
| Exact pairs | `axiom-exact-pairs run`, `recheck` | Exact keyed-byte comparison, Common Verification Record (CVR), independently recomputed report |
| Z3 SMT | `axiom-check check-smt2`, `axiom.backends.z3.solve_smt2` | `SAT`, `UNSAT`, or `UNKNOWN` for one encoded assertion context |
| Lean comparator | `axiom-lean-verify` | `ACCEPTED`, `REJECTED`, or `INCONCLUSIVE` for the supplied challenge and solution under its policy |
| Lean input inspection and pin preflight | `axiom-lean-verify --inspect`, paired `--expected-project-manifest-sha256` / `--expected-config-sha256` | [Read-only input measurements and independent pre-execution pin checks](docs/LEAN_ADAPTER_0.1.md#review-and-pin-the-selected-inputs-before-running), not proof or authentication |
| Lean record exchange | `axiom-lean-export`, `axiom-lean-recheck` | Export a complete comparator execution and reconstruct the CVR from archived evidence |

**Optional Z3:** install with `python -m pip install -e '.[z3]'`. A solver result concerns the submitted formula and assumptions, not an informal claim. The CLI bounds input size (1 MB), nesting, lexical tokens and solver time; its worker deadline also covers parsing and startup. The standalone in-process Python adapter bounds solver checking, not startup/parsing. Neither is an OS memory/security sandbox; use controlled local inputs. See [Z3 Adapter 0.1](docs/Z3_ADAPTER_0.1.md).

**Optional Lean:** requires Linux, bubblewrap, a non-root user, a clean workspace, a generated Lake manifest and the pinned Lean 4.37.0 toolchain. Lake's paranoid comparator uses the Lean kernel and additional checkers; the challenge, imports and permitted axioms must be reviewed. See [Lean Comparator Adapter 0.1](docs/LEAN_ADAPTER_0.1.md).

For archived Lean executions, [export the CVR](docs/COMMON_VERIFICATION_RECORD_0.1.md#lean-comparator-export) and [recheck it offline](docs/COMMON_VERIFICATION_RECORD_0.1.md#offline-recheck) against independently reviewed statement and configuration bindings. The optional `--reconstructed-challenge` checks independently reconstructed challenge bytes, not the correctness of their upstream translation.

## For agents and integrators

Start with the exact versioned contract, not the repository description. These are local CLI/Python interfaces and selected bounded loopback routes, not a public deployed API.

| Contract | Versioned format / specification |
| --- | --- |
| Claim and evidence bundle | [Claim Bundle 0.1](docs/CLAIM_BUNDLE_0.1.md) · [JSON Schema](src/axiom/schemas/claim-bundle-0.1.schema.json) |
| Portable verification record | [Common Verification Record 0.1](docs/COMMON_VERIFICATION_RECORD_0.1.md) · [JSON Schema](src/axiom/schemas/verification-record-0.1.schema.json) |
| Keyed-byte input and expected keys | [AXIOM-KEYED-BYTES/0.1](docs/COMMON_VERIFICATION_RECORD_0.1.md#portable-keyed-byte-comparison-and-offline-recheck) · [AXIOM-EXPECTED-KEYS/0.1](docs/COMMON_VERIFICATION_RECORD_0.1.md#bind-the-expected-sampling-keyset) |
| Backend integration | [Lean comparator](docs/LEAN_ADAPTER_0.1.md) · [SMT adapter](docs/Z3_ADAPTER_0.1.md) |

Integration checklist:

1. Independently review and pin the expected claim, inputs, configuration and sampling design.
2. Select the appropriate verification method; retain original artifact bytes, digests and reports.
3. Validate against the matching schema and reject unknown versions or malformed inputs.
4. Recheck using the original evidence and independently expected identities and digests.
5. Preserve backend status and all limitations. Do not infer proof, authentication or canonical registry admission from a successful replay.

For exact-pairs automation specifically, exit code 0 means the comparison ran or the replay agreed with its archive. Exit code 2 means invalid inputs, disagreement with the archive or an unmet status expectation. Inspect `recorded_status` separately. If a reviewed keyset is required, require `expected_keyset_checked: true` and the independently expected `expected_keys_sha256`.

### Outcome semantics

| Backend status | Meaning |
| --- | --- |
| `ACCEPTED` | The named backend accepted the exact submitted subject under its recorded rules |
| `REJECTED` | The backend explicitly rejected that subject |
| `INCONCLUSIVE` | No reliable backend decision was obtained |
| `SAT` | The encoded constraints have a satisfying assignment |
| `UNSAT` | The solver reports that the exact encoded constraints have no satisfying assignment |
| `UNKNOWN` | The solver did not decide within its configured conditions; inspect the reason |

A `CONSISTENT` replay can carry a `REJECTED` comparison. Exit 0 means the explicitly requested check succeeded as specified, not that a scientific claim is true. SMT result agreement does not authenticate a solver build, machine or producer. An outer worker deadline is an error, not `UNKNOWN`.

The Claim Bundle separately supports `PROVED`, `DISPROVED`, `TESTED`, `REPRODUCED`, `PARTIALLY_VERIFIED`, `INCONCLUSIVE` and `UNSUPPORTED`. These are scoped claim-level declarations, not automatic mappings from a backend status. A rejected proof alone is not a counterexample; passing tests alone is not mathematical proof.

## Project status

**Working in the controlled local research toolkit**

- Versioned schemas and local validation with evidence digest checks.
- Exact-pairs run/recheck, including reviewed expected-key manifests.
- Explicit local router for bundle, exact-pairs and bounded optional Z3 SMT checks; independently pinned saved-envelope rechecks (SAT/UNSAT only for SMT).
- Typed local check plans with pinned inputs, explicit result expectations and saved-report replay.
- Typed finite integer universal assertion subset with exact exhaustive verification and counterexample evidence. [Finite rational grids](docs/RATIONAL_ASSERTION_0.1.md) extend standalone exact checking to rational coordinates and coefficients without unit scaling; [portable rational CVRs](docs/RATIONAL_RECORD_0.1.md) preserve full rational witnesses and scoped outcomes. [Portable finite CVRs](docs/FINITE_RECORD_0.1.md) can be independently replayed without canonical admission.
- Standalone [bounded polynomial-grid assertions](docs/POLYNOMIAL_ASSERTION_0.1.md) support exact nonlinear rational terms without generalization beyond the declared finite grid. [Portable polynomial CVRs](docs/POLYNOMIAL_RECORD_0.1.md) preserve actual exact monomial witnesses and replay evidence.
- Real pinned Lean comparator CI on trusted examples, including valid theorem acceptance, custom axiom rejection and Library importer roundtrip; **separate** fresh nested isolated archive replay remains blocked in the tested CI environment.
- Exact symbolic polynomial and common-domain rational-function identities, sufficient whole-interval and bivariate rectangle nonnegativity, independent integer/polynomial certificate verification, and scoped portable formal records where explicitly supported.
- Exact rational linear implication and propositional resolution proof/refutation, rational matrix rank, system consistency/inconsistency/uniqueness and complete affine solution-basis verification; bounded exact synthesis independently checks every decisive candidate.
- Actual NOAA/Palmer source mapping, literal NOEMA quantity bridge, dependency-aware workflows, and independently replayed Library-bound plan receipts. Standalone affine decisive bundle verification independently checks original source and native proof, without rerunning synthesis.
- Installed profile catalog (43 commands, 52 packaged schemas, 6 additional known format identifiers; opt-in [Carcara proof-check profile](docs/CARCARA_LOCAL_PLAN_0.1.md)), pinned format-only inspection and fixed local doctor smoke checks.
- Token-controlled bounded loopback API v1/v2/v3 for explicitly supported resolution/linear evidence, independent certificates and fixed NOAA/Palmer source-only mappings; actual live local socket/native parity, not a public service.
- Portable CVR export and offline replay; [explicit receipt 0.2](docs/PLAN_RECEIPT_0.2.md) supports independently pinned formal plan 0.7 replay without changing legacy receipt 0.1; cross-repository integration with [LibraryOfAlexandriAI](https://github.com/e-gnatakis/LibraryOfAlexandriAI) uses separate reviewed candidate evidence, not automatic promotion.

**Still open**

- General AnTT and Rocq backends remain open; the [first bounded AnTT experiment](docs/ANTT_FIRST_EXECUTED_OBSERVATION.md) actually checked a fixed natural-number identity and an incorrect-proof control. It is not a supported backend, independent proof assistant or universal scientific check.
- General typed claim semantics beyond the supported finite, exact symbolic and source-specific subsets; orchestration beyond local bounded dependency plans and a production verification service. See the [updated acceptance criteria](docs/CHECK_PLAN_0.1.md#acceptance-criteria-beyond-this-local-prototype).
- Trusted producer authentication, independent scientific interpretation, and a general-purpose evidence registry.

See the [current release gates](docs/RELEASE_GATES_CURRENT.md) for the latest exact merged-source CI, install instructions and outstanding release decisions. See the [acceptance and release status](docs/ACCEPTANCE_AND_RELEASE_STATUS.md) for the historical actual merged CI, exact independently rerun workflows, source integration boundaries and the outstanding license, release, dependency/security and portability gates. The [Palmer flipper sample checker](docs/PALMER_FLIPPER_SAMPLE_0.1.md) independently maps the recorded species flipper-length means and contrasts, including missing-sex observations, to exact native rational assertions. The [displayed rounding quotient checker](docs/ROUNDING_QUOTIENT_0.1.md) independently verifies actual CODATA numeric display consistency and synthetic disjoint controls without interpreting measurement uncertainty or replicating the adjustment. The [NOEMA CNF report replay](docs/NOEMA_CNF_REPLAY_0.1.md) independently checks three actual public report projections against their original propositional evidence; it does not authenticate the actor or interpret a native NOEMA message by itself. The [dependency observation](docs/DEPENDENCY_OBSERVATION_0.1.md) documents the declared and observed runtime/build dependencies without claiming a lock, security scan or verified license rights. No completion percentage or production release is asserted.

The [historical Michelson cross-source replay](research/michelson-r-replay/README.md) recomputes three published numerical summaries from independently pinned R data, with native exact aggregate controls. Direct NIST raw replay remains NOT_RUN; this is not measurement or whole-paper verification.

The [Count-catcher regression replay](research/count-catcher-nohint-replay/README.md) independently counts one pinned author-repository Boolean fixture with native finite enumeration and separate exact cross-checks, without executing the upstream proof tool or verifying its certificates.

AXIOM is not a hostile-input multitenant service, deployed public verification API or universal proof engine. Source provenance, producer identity, sampling independence, scientific interpretation and the exact statement-to-claim correspondence require separate review.

## Development and reuse

```sh
python -m pip install -e '.[z3]'
python -m unittest discover -s tests -v
```

Without the optional Z3 extra, its test module is skipped. Lean integration has separate toolchain requirements. Review [CI workflows](.github/workflows/) for the actual test configuration.

A limited original-material license is defined in [LICENSE-SCOPE.md](LICENSE-SCOPE.md), effective only upon merge of that scope to `main`. It covers only the exact listed source versions under Apache-2.0 and original documentation prose under CC BY 4.0; all other paths and third-party material are excluded from this grant. A project-wide license and public distribution decision remain pending. See the [open-source adoption register](docs/OPEN_SOURCE_ADOPTION.md) for incorporated tools and their respective scopes. Keep source code, fixtures, research data and quoted content separately attributed; include source revision, applicable terms and reproduction steps when contributing evidence.
