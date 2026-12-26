# Lean archive replay: actual proof execution, not just archive integrity

The existing `axiom-lean-recheck` reconstructs a historical CVR from its
archived adapter report and reviewed project bytes. It returns
`proofs_executed: false`: this is offline integrity/metadata consistency,
not a new proof check. The new `axiom-lean-replay` command first performs
that historical recheck, then actually invokes the pinned Lean Lake
paranoid comparator on a fresh copy of the exact reviewed project.
No Lean report is simulated when the backend or sandbox is unavailable.

The new route deliberately accepts only a **dependency-free, reviewed
TOML Lake project**. It checks the raw record, raw adapter JSON, reviewed
binding bytes and deterministic file manifest against independently
supplied SHA-256 pins. It copies only the exact manifest's regular files
into a new scratch directory, refusing symlinks, extra files/directories,
build state, executable Lake scripts/configuration, unknown configuration
fields, and dependencies. The reviewed historical manifest version 1.2.0 and Lean
4.37's manifest version 1.3.0 are the only explicitly allowed versions,
with exact dependency-free shape and empty package list. Limits are 256 files, 16 MiB total sources, and
a 1–600 second comparator timeout. No update, dependency install or
untrusted config execution is requested. The caller must review the challenge,
the solution, the permitted axiom policy, and any dependencies in the
preinstalled trusted toolchain. This is a controlled local archive workflow,
not a general untrusted-code service.

## Required execution environment

Use Python 3.11+ for strict TOML parsing, Linux nonroot, an installed trusted
Lean 4.37.0 direct binary toolchain and bubblewrap. The new worker checks
actual Lean and Lake version outputs, executes the existing
[paranoid comparator contract](LEAN_ADAPTER_0.1.md), and additionally requires
an **outer bubblewrap network namespace** with cleared environment. The worker imports only the trusted caller's resolved
installed AXIOM and known dependency roots; ambient PYTHONPATH and user-site
lookup are not inherited. There
is no fallback to run without the outer isolation or without the inner Lake
sandbox. No toolchain or dependency is downloaded by the rerun.
An unavailable binary, denied namespace, failed build/kernel, timeout or
inconclusive report is a failure, not a successful historical replay.

The adapter requires a trusted local process and OS; outer namespace and
comparator sandbox are layers, not a claim of a fully hostile-input resource
isolation service. No OS memory quota or universal wall-clock guarantee is
provided. A supplied executable path is an explicit trusted installed local
toolchain, not code selected by the received archive.

## Actual archived proof: EXP-020-E basis check

This example uses the previously reviewed public
[Library archive at its pinned checkout](https://github.com/e-gnatakis/LibraryOfAlexandriAI/tree/cd2524039210aef5d688c3f4dbb339f1fa2052f8/experiments/exp020-lean).
It contains the named Lean basis-product theorem, challenge and exact
solution, pinned Lake configuration and historical accepted adapter report.
No protected/private data is needed. The independently reviewed source
record and binding digests below refer to that exact archive.

```sh
python -m pip install -e .
# Set these to the reviewed local checkout and trusted direct Lake binary.
LIBRARY=/path/to/LibraryOfAlexandriAI
LAKE=/path/to/lean-4.37.0-linux/bin/lake
root="$LIBRARY/experiments/exp020-lean"
sample="$root/evidence/50606046735/basis"
work=$(mktemp -d)
axiom-lean-replay "$sample/record.json" "$sample/adapter.json" "$sample/project" \
  --record-sha256 3d517fde100dc47491872c606dbcb41932092cc6b12a0ef0653f333ca4a11237 \
  --report-sha256 61e43607457cd2eaca9d0620fa1b74db747b0837b006e94dc2dbb4c3b5ce380a \
  --bindings "$root/basis/lean-bindings.json" \
  --bindings-sha256 245695693f09267f9331330ed4373aea4dcbf4cdc8260b149ef075d8f028801d \
  --project-manifest-sha256 3d0e5fa5a61f18392df11644828822522947014495b4857e3e852aafd7d428a4 \
  --library-claim claim-exp020-e-basis-f2 \
  --source-commit 86db0ef009029729c1f26d3a644a207151c3ca40 \
  --expect-status ACCEPTED --lake-executable "$LAKE" \
  --timeout-seconds 300 --output-dir "$work/fresh"
```

The CI integration also takes the actual valid fixture and actual forbidden
custom-axiom rejection from the existing pinned Lean job, creates independently
reviewed bindings for those known local artifacts, then reruns both in fresh
network-isolated copies. The archived Library proof is independently pinned
before rebootstrapping, not generated from the same new proof execution.
A missing toolchain and an altered solution must fail. Local offline tests
use synthetic adapter metadata solely to exercise safety/error paths; they
are not evidence of kernel execution.

## Distinct statuses and actual new evidence

Only an actual matching ACCEPTED or policy/statement REJECTED outcome can
return success. ACCEPTED requires all six paranoid kernel reports successful.
REJECTED means the comparator rejected the statement match or axiom policy,
not that the proposition is mathematically false. Kernel crashes, malformed
reports and missing environments are INCONCLUSIVE. The caller must explicitly
expect the archived outcome; there is no success for INCONCLUSIVE archives.
A changed outcome is a failed replay, not an automatic new claim verdict.

Output `AXIOM-LEAN-ARCHIVE-REPLAY/0.1` separates historical consistency,
historical recorded status, actual fresh status, installed Lean/Lake version outputs, all five preparation
stages, statement and axiom stage judgements, and all individual kernel judgements. `actual_comparator_executed`
indicates the real rerun, while `all_six_kernels_accepted` is true only on
genuine accepted proofs. Policy rejection is separately flagged. The new
output directory holds the complete fresh adapter report and reconstructed
CVR, with exact raw digests included in the replay result. Fresh timings
and reports need not byte-match the historical execution; new report bytes
and source manifest are checked against the exact reviewed configuration and
fresh comparator decision. Original archive remains unchanged.

`producer_authenticated`, `truth_established` and
`canonical_promotion_authorized` remain false. A real accepted Lean proof
establishes only the named formal statement under its reviewed challenge,
imports, toolchain and axiom configuration. Formalization fidelity to the
scientific claim is separately reviewed. No library claim becomes canonical.

Any invalid pin, archive, missing environment, inconclusive/mismatching
result or sandbox failure exits 2 with no stdout success record. No
successful output directory is created; failed I/O can leave incomplete
output and should not be ingested. The old offline recheck remains unchanged.
