# AXIOM research basis update — 2026-12-26

This is a bounded source and experiment review. It does not change installed AXIOM
profiles, import third-party code, enable another workflow, publish an artifact,
or establish scientific correctness.

## Contemporary formal methods: retain a narrow AnTT gate

Verified upstream [AnTT README](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/antt/README.md)
and [core checker contract](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/antt/docs/core-checker.md)
at commit `3237c1496bb7566637d2bacf51c67d8c984d4e56`, including exact Git blob IDs
`e4bd253a3aefd489ba5b06c89bc88b93e9a6024e` and
`ff97109324101c728d6261d4643a396c37e05c7c`. The
[root license](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/LICENSE)
is Apache-2.0 (blob `16fe87b06e802f094b3fbb0894b137bca2b16ef1`);
[AnTT third-party notices](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/antt/NOTICE.md)
(blob `ae754273792884e7e5d4a746dfe97069367bf853`) identify, among other
terms, MIT, Apache-2.0, BSD-3-Clause and Apache-2.0 with LLVM exceptions.
This is a notice inspection, not a complete dependency license audit.

AnTT is an unmaintained research preview; the upstream build estimate is about
15 minutes/9 GiB. Fast checking trusts elaboration, serialization, cache and
toolchain; the slow kernel's model proof is not published and does not cover the
entire implementation. The kernels share code ancestry and trusted components.
Review the elaborated statement, transitive assumptions and actual named negative
diagnostic instead of relying on a successful build or an isolated exit code.
This makes the tool an experimental additional comparator, not a replacement for
Lean or an automatic scientific verification mechanism.

AXIOM [#79](https://github.com/e-gnatakis/AXIOM/pull/79) merged at
`102f7381d6017dd063a992376c17f22838dc1225`. Its
[trusted fixture experiment](ANTT_TRUSTED_FIXTURE_EXPERIMENT.md) remains **NOT_RUN**:
an exact-merge workflow-dispatch lookup returned no runs. The
[ordinary validation run 51918366151](https://github.com/e-gnatakis/AXIOM/actions/runs/51918366151)
succeeded, but did not execute AnTT. The required separately authorized owner
dispatch has not occurred. Do not retry via another authorization route.
Only the existing documented, bounded manual experiment should be considered.

Full Rattle bootstrapping is deferred. Its pinned
[build documentation](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md)
(blob `30091a2029292f2cf189f3dbd6baff08319ab4d6`) identifies approximately
4–6 hours on 12 cores with 32 GiB memory; the final executable's own verification is
incomplete and the source-to-MIR translation is trusted. The documented cloud
resource constraint and lack of an approved suitable free build environment
remain. No binary, build, proof, or security isolation was obtained.

## Contemporary artifact provenance: candidate, not adopted

Reviewed [in-toto Attestation Framework Statement v1](https://github.com/in-toto/attestation/blob/e3812a5945cb419e3829a416ea7fbed3e725bae2/spec/v1/statement.md)
and its [validation model](https://github.com/in-toto/attestation/blob/e3812a5945cb419e3829a416ea7fbed3e725bae2/docs/validation.md)
at commit `e3812a5945cb419e3829a416ea7fbed3e725bae2`, blobs
`630f773cb530fe5989fe2dbc30e7f73239cd943a` and
`e2bfa20c69707b34c486f1df03c0d1a8cc7b37a5`; the
[license](https://github.com/in-toto/attestation/blob/e3812a5945cb419e3829a416ea7fbed3e725bae2/LICENSE)
(blob `702a3365c0666d8dd0658820ebaa157e7c2f5c27`) is Apache-2.0.
The separation of immutable artifact digest, typed predicate and authenticated
envelope is a useful design reference for the AXIOM release gate. The supplied
validation model also requires known attester identities, acceptable digest
algorithms, a matching artifact digest and policy interpretation; a hash or
unsigned JSON alone is not authenticated provenance. A byte-identical result
does not authenticate its producer. Record the exact source and artifact first,
then consider a separately reviewed release attestation design with modified
artifact, wrong key and wrong predicate controls. No signing identity,
credentials, new dependency or changed acceptance semantics are proposed here.

## Historic paper candidate: Longley (1967)

NIST's [Longley StRD dataset page](https://itl.nist.gov/div898/strd/lls/data/Longley.shtml)
attributes the classic regression benchmark to J. W. Longley's 1967 JASA paper.
The official [certified values](https://itl.nist.gov/div898/strd/lls/data/LINKS/v-Longley.shtml)
list R-squared = 0.995479004577296. The
[certification method](https://www.itl.nist.gov/div898/strd/lls/data/LINKS/c-Longley.shtml)
describes the least-squares model and high-precision reference calculations.
The only tested claim here is the displayed value for this exact tabulated
dataset and intercept model, not the paper's conclusions, its historical
importance claim, population fit, causality or performance of any published
statistical program.

Downloaded the official [ASCII source](https://itl.nist.gov/div898/strd/lls/data/LINKS/DATA/Longley.dat)
on 26 December 2026: 2,987 actual bytes, SHA-256
`fc4b0c824f8f0b834eb8e7d1c4c7e0b3cebdd7987bcb085e8f5e1007582480ea`.
Read the [NIST data-use policy](https://www.nist.gov/open/license); it
distinguishes standard reference data, employee-created works and extramural
works. The original paper/data lineage and redistribution license are not resolved
by this review. The source dataset and paper are not included here; fetch the
official source independently under applicable terms and supply the local file.
The derived calculation and self-authored fixed-source research script are
included, without copying paper prose or original rows.

Actual CPython 3.12.16 standard-library Fraction replay used two distinct
algorithms (normal equations with exact elimination, and exact orthogonal
projection of the same original design columns). Both agreed on the residual
sum of squares and full design rank 7 (16 observations, six predictors plus
intercept); exact residual dot products with all seven design columns were zero.
The shared arithmetic/parser/source means this is algorithmic corroboration,
not independently implemented or external peer review.

Observed exact R-squared:
`7073639946277218272853334871915914767398851/7105765077668168833107535069710790031636176`.
The actual exact strict rounding interval test accepts NIST's displayed 15-place
value and rejects the deliberately adjacent higher value 0.995479004577297.
The [recorded report](../research/longley-replay/report.json) records signed exact
margins and flags; report SHA-256
`cf8f06e852e0f934b9901b65b0c6fc4315edeb0e483a932906e15de383b2320a`.
The same bytes were produced with Python optimization enabled. A single-byte
source mutation was refused with status 2 in both modes and a missing file was
refused with status 2, all with empty stdout.

To reproduce from the repository root with a separately obtained local source:

```sh
python research/longley-replay/replay.py /path/to/Longley.dat > local-longley-report.json
cmp local-longley-report.json research/longley-replay/report.json
sha256sum local-longley-report.json
```

The [script](../research/longley-replay/replay.py) is a standalone candidate,
not a new AXIOM native verification profile. In particular, existing
[linear-system](LINEAR_SYSTEM_0.1.md) literal and dimension bounds do not cover
this dataset's direct design and normal equations; do not broaden them merely
to fit one result. A future domain adapter would require a separately reviewed
rational regression certificate contract and independent review, plus preserved
source provenance and appropriate source rights. No whole-paper validation,
canonical knowledge admission, registered scientific verdict or external
execution of untrusted data/code is represented by this experiment.
