# Dependency-aware local check plan 0.6

A research workflow can require a valid input bundle before running a check,
or run an additional check when a reviewed negative control is actually rejected.
Version 0.6 supports those explicit dependencies among the existing local methods.
It does not run arbitrary code, produce new inputs, authorize actions, or infer
that a claim is true.

Every step adds a required `requires` array (empty for independent steps).
Each entry has exactly a `step_id` and a `required_status`. All requirements
must match. The allowed outcomes depend on the predecessor method:

| Method | Required outcomes |
|---|---|
| validate-bundle | VALIDATED |
| replay-exact | ACCEPTED, REJECTED |
| check-smt2 | SAT, UNSAT |
| check-finite, replay-finite-record, replay-rational-record, replay-polynomial-record | ACCEPTED, REJECTED, INCONCLUSIVE |

An archive's outer CONSISTENT status describes replay integrity, not its
recorded claim outcome. A consistent replay of a rejected assertion supplies
REJECTED, never ACCEPTED or CONSISTENT as a prerequisite outcome.
NOT_RUN cannot be requested as a successful prerequisite.

The manifest is independently pinned. All references, cycles, duplicate
requirements, incompatible statuses and step limits are checked before
any preparation or backend call. All input paths and pins are preflighted,
including blocked steps. Forward references are allowed. The deterministic
topological order takes the earliest declared ready step at each iteration.
Reports follow that order. Each step reports its execution state, decision
status, requirements, ordered unsatisfied blockers and envelope (null for
NOT_RUN). An unmet dependency can propagate NOT_RUN transitively. A malformed
input or actual executed check whose expected result differs is a plan error,
not a recoverable branch condition. The result remains scoped and does not
authorize canonical admission.

## Run the real examples

From the repository root after installing AXIOM:

```sh
axiom-plan examples/check-plan/dependency-plan-v06.json --root examples --plan-sha256 862abee45b2b371a3f08faaa6b14e0f0850a96be4cb1fad53ab3231f75de9dd2 > /tmp/axiom-dependency-report.json
```

This executes five checks; three do not run. The archive's REJECTED outcome
blocks rational-accepted and its dependent comparison, while an INCONCLUSIVE
rational result blocks polynomial-inconclusive. A separate polynomial negative
control executes after explicit REJECTED and ACCEPTED prerequisites. Its result
is still REJECTED. Exit 1 means COMPLETED_WITH_NOT_RUN, not an all-executed
success. Repeat the same command with `--compare-report /tmp/axiom-dependency-report.json`
(without redirecting to that file): exact recomputation must give the same
report and exit 1.

```sh
axiom-plan examples/check-plan/dependency-plan-all-executed-v06.json --root examples --plan-sha256 7bbdbd80fe1a9cefb14967409fad2423013f8a51509434ad661cc0ea79acbec2
```

The second manifest changes the two blocking prerequisites to match their
actual recorded outcomes. All eight checks execute. Exit 0 means
ALL_EXPECTATIONS_MET, including expected negative controls; it never
means all claims are accepted. Invalid manifests, artifact pins, executed
check mismatches or altered saved reports exit 2 without a report.
Versions 0.1–0.5 retain their original ordering and outputs.

This is local bounded DAG orchestration (1–8 predeclared checks, at most
seven prerequisites per step). No generated tasks, retries, arbitrary shell,
cross-process scheduler, remote execution, authentication or resource tenancy.
