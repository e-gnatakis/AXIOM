# Local dependency-aware formal evidence plan 0.7

This version extends the explicit dependency-aware 0.6 plan to run real independent formal certificate checkers and explicit evidence checks in one caller-owned local workflow. It does not infer a theorem from another theorem, translate arbitrary claims, or choose a backend automatically.

## Methods and scope

Existing 0.1–0.6 methods and output formats remain unchanged. Version 0.7 additionally supports:

| Explicit method | Actual execution | Decision status |
| --- | --- | --- |
| verify-identity-certificate | Independent integer polynomial identity certificate verifier | ACCEPTED or genuine REJECTED refutation |
| verify-interval-certificate | Independent whole-interval Bernstein coefficient and cover verifier | ACCEPTED or genuine REJECTED witness |
| verify-box-certificate | Independent bivariate tensor coefficient and dyadic cover verifier | ACCEPTED or genuine REJECTED witness |
| verify-rational-function-certificate | Independent integer ratio identity on nonempty common nonzero rational domain | ACCEPTED or genuine REJECTED defined witness |
| check-linear-evidence | Explicit pinned rational affine implication evidence (or no supplied evidence), exact nonnegative combination and feasible witness or direct refutation | ACCEPTED, REJECTED, or INCONCLUSIVE |
| check-box-nonnegativity | Bounded existing box **producer** checker, not an independent certificate | ACCEPTED, REJECTED, or INCONCLUSIVE |

For every formal method specify `artifact`, `report`, `claim_id`, independently expected status and independently pinned assertion and formal envelope schema digests. Certificate methods require the exact certificate and its schema pin; linear evidence requires an evidence schema pin and an explicit evidence artifact or null. Each artifact object is a safe relative path and exact raw SHA-256. A declared source commit is a historical reference, not authenticated authorship. The input plan itself and the 0.7 plan schema also require independent raw pins.

Preflight checks every declared artifact, including future NOT_RUN steps, before any backend begins: safe local-root paths, raw size/pin and applicable exact package schema pins. Formal methods additionally check source/evidence structure, exact rational syntax, claim identity and archived report bindings where applicable. It does not independently prove a dependency-blocked certificate: mathematically checking a blocked step would contradict NOT_RUN. The preflight parser validates the linear source without invoking its evidence verifier. Direct `check-finite` also parses and checks the independently pinned assertion, its native size/domain bounds and claim identity before any backend execution, even if a dependency will block it; no finite assignments are evaluated during preflight. Other direct methods retain their method-specific preflight and execution checks. Plan versions 0.1–0.6 retain their original semantics. Each actually executed method recomputes its result against the applicable expectations. For formal methods with a declared archived report, require **raw canonical byte equality** with the independently pinned archive; direct methods retain their method-specific report checks. No partial success report if an executed check fails.

A formal envelope has status `CERTIFICATE_VALID` for the four certificate methods, and a separate `decision_status` (which can be REJECTED). Its exact native report and all input/report/schema pins are included. Direct methods retain their actual status, including INCONCLUSIVE, and do not claim independent certificate validity. The 0.7 report includes the plan schema pin and every preflight pin set, including NOT_RUN steps. Overall exit 0 means every actual result matched the reviewed expectations; exit 1 means at least one dependency prevented execution; exit 2 means invalid input, digest mismatch, failed actual check or report disagreement. The legacy portable receipt 0.1 remains **0.6 only**. Use explicit [receipt 0.2](PLAN_RECEIPT_0.2.md) for a fresh pinned plan 0.7 replay; no implicit receipt conversion or canonical admission.

## Actual mixed local workflow

The committed [complete](../examples/formal-plans/complete.json) and [blocked](../examples/formal-plans/blocked.json) examples carry eight control gates. The public Library source assertions, certificates and reports are copied unchanged from commit `b07e47db8646d172580b4954577c4c651da8507a` (see [source provenance](../examples/formal-plans/source-provenance.json)). The rational-function certificate and linear generated evidence were actually created and independently checked with AXIOM commit `67220db7d9802507e0122c1c7aba5e589e0c2e36`.

| Step | Complete plan actual scoped outcome | Blocked plan |
| --- | --- | --- |
| Library Sophie-Germain identity | ACCEPTED, independent certificate valid | Executed |
| Library quarter-root interval cover | ACCEPTED, independent certificate valid | Executed |
| Library product-square box cover | ACCEPTED, independent certificate valid | Executed |
| Library shifted false box control | REJECTED, independent refutation certificate valid | Executed |
| Library nondyadic root bounded check | INCONCLUSIVE, unresolved producer bound, **no certificate** | Executed |
| Common-domain rational-function identity | ACCEPTED, independent certificate valid | NOT_RUN |
| Linear implication with actual generated evidence | ACCEPTED, feasible rational witness and exact combination | NOT_RUN |
| Contradictory-premises candidate evidence | INCONCLUSIVE, no feasible supplied witness | NOT_RUN |

These gates are a reviewed workflow control policy: the known good and bad controls must behave as expected before later checks, not a logical implication between distinct claims. The blocked variant deliberately requires ACCEPTED from the false box control, which actually gives REJECTED. The function check is skipped, then linear proof and linear nonproof are transitively NOT_RUN. The separate nondyadic producer check still runs. This demonstrates actual negative/unknown decisions and blocked execution; it does not turn them into proof, failure of independent checking, or scientific truth.

## Run and independently recheck

```sh
axiom-plan examples/formal-plans/complete.json --root examples \
  --plan-sha256 94eaa47821cb75d14f12c413834cef0c11522b61d5c10ee22592944ebcd56c3b \
  --plan-schema-sha256 d2bd2d6fa358babc382bb8c215df21cb078548168e18b1b4d7a2f01073b49982 \
  > complete-report.json
axiom-plan examples/formal-plans/blocked.json --root examples \
  --plan-sha256 7ea7dde2eb68e430074dd7249dcbcb278b33e5dbbd1c8acea46195fdd89fbb1c \
  --plan-schema-sha256 d2bd2d6fa358babc382bb8c215df21cb078548168e18b1b4d7a2f01073b49982 \
  > blocked-report.json
```

Actual complete exit 0, eight executed, report SHA `75f710805f903344a47b714be048cdcc91fefa9215497319392474c5a6d3cbe9`. Actual blocked exit 1, five executed and three NOT_RUN, report SHA `748c51dd4503defbe6d151e4957e4fbd9de62840cc3484e1c4316a7c02b70dae`. Add `--compare-report complete-report.json --report-sha256 75f710805f903344a47b714be048cdcc91fefa9215497319392474c5a6d3cbe9` to the complete command to require raw saved report recheck (equivalent JSON with different bytes is not sufficient). The independently pinned aggregate report must be a bounded regular file with matching raw SHA-256 before any step is prepared or executed. After actual replay, the report pin is checked again and the independently recomputed complete report must match the preflighted raw bytes.

The eight-step bound, relative-path restrictions, arithmetic/certificate bounds and overall report size limits remain. No production service, identity authentication, automatic scientific interpretation, arbitrary code execution or canonical registry promotion.
