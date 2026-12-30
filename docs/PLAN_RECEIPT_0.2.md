# Portable formal dependency-plan receipt 0.2

The existing [receipt 0.1](PLAN_RECEIPT_0.1.md) and its verification output
remain byte-compatible and explicitly limited to dependency plan 0.6.
The new, explicitly selected **receipt 0.2** creates and rechecks a portable
observation of actual [formal plan 0.7](CHECK_PLAN_0.7.md) replay. The
existing 0.7 verifier already supports independent interval/box/identity/
rational-function certificates and explicit linear/box evidence, but the
0.1 receipt could not consume 0.7 plans or preserve those certificate/evidence
roles and formal schema pins. This adds portable transport for existing
methods, not a new verification or claim translator.

The closed [receipt 0.2 schema](../src/axiom/schemas/plan-receipt-0.2.schema.json)
SHA-256 `5efc61b52d24c6dfdeb52c02b8ad6ffd405662101c9a7c8635f75c5d2077b52b`.
Use the same existing CLI command with `--receipt-version 0.2`, independently
pinned plan 0.7 schema, receipt schema, raw plan, raw saved plan report,
and, for verify, raw receipt. Omitting the version remains receipt 0.1.
No automatic version negotiation from a received receipt, no implicit
conversion of older archived receipts, no new process or solver method.

Receipt generation runs the existing 0.7 dependency plan from the trusted
local root. Every declared artifact and exact packaged schema is preflight
checked, including for blocked steps, then the eligible backend checks are
actually recomputed. The entire saved raw plan CLI report must match the
fresh one byte-for-byte, not merely as equivalent JSON. Receipt generation
compares the actual preflight role map to the declared artifact and schema
roles and binds the exact receipt schema/plan/report digests. The independently pinned raw saved report
and both top-level schema pins are rechecked after execution. These are
bounded sequential checks, not an atomic filesystem snapshot. Verification recomputes the receipt
and compares exact bytes without parsing or following any received receipt
path. Received paths are descriptive, never authorization. Caller must trust
and separately supply the pinned local root and reviewed source artifacts.

## Receipt and verification fields

The top-level format is AXIOM-PLAN-RECEIPT/0.2; plan format is
AXIOM-CHECK-PLAN/0.7 and report format AXIOM-CHECK-PLAN-RESULT/0.7.
The prior top-level fields preserve explicit plan exit code, actual executed
and NOT_RUN counts, scope flags and SHA-256 pins. Each step retains exact
execution order, method, independently expected and observed decision,
dependencies and blockers, declared artifact roles/path/digest, declared
schema pins and canonical envelope digest. In addition:

- certificate and evidence roles preserve actual declared source bytes;
  an explicit null evidence input does not fabricate a file.
- formal envelope/certificate/evidence schema pins remain individually named.
- claim_id and declared_source_commit preserve plan declarations (or null);
  they are not authenticated scientific claim identity or producer identity.
- preflight_status PIN_CHECKED and preflight_pins record the actual 0.7
  runner's checked role-to-digest map, also for NOT_RUN. They do not mean a
  blocked certificate's mathematical assertion ran.
- envelope_status distinguishes the actual transport status such as
  CERTIFICATE_VALID from the decision status such as REJECTED. NOT_RUN has
  both null envelope status and null envelope hash. An accepted negative
  certificate verification is not acceptance of the false original claim.

The verify result uses AXIOM-PLAN-RECEIPT-VERIFICATION/0.2, status
CONSISTENT, exact receipt/receipt-schema/plan/plan-schema/report SHA-256
values, plan status, plan exit code, counts and explicit scope flags.
Exit 0 means the supplied receipt matched **actual local replay**, which
can include deliberately blocked steps. Invalid, stale or mismatched
inputs/receipt/report exit 2 with no success output. The existing receipt
byte limit is 64 KiB. No signature, source authentication, scientific
interpretation, canonical admission or update to a knowledge registry
is represented by this transport.

## Actual formal complete and blocked regression

The prior reviewed formal 0.7 example plans and raw report SHA-256 values
remain unchanged. The new receipt code was exercised against actual native
plan replays, with only the new local plan/schema/report/receipt bytes
passed in-memory in the preliminary read-only environment; exact existing
assertion/certificate/evidence/report file preflight and native backends
executed normally. The complete plan produces eight actual checked steps;
the blocked control produces five actual steps and three NOT_RUN. Incoming
repinned receipt path alteration and raw report alteration fail closed.

| Plan | Actual plan report SHA-256 | New receipt 0.2 SHA-256 |
| --- | --- | --- |
| [Complete](../examples/formal-plans/complete.json) | `75f710805f903344a47b714be048cdcc91fefa9215497319392474c5a6d3cbe9` | `70613d3961844ee682d2579decb85cb84a03fd24e6e0bafeac81e4f46976c8a9` |
| [Blocked](../examples/formal-plans/blocked.json) | `748c51dd4503defbe6d151e4957e4fbd9de62840cc3484e1c4316a7c02b70dae` | `cd5118cd0e05404928a73e2edf614bb77773e00c7835754df50905acb836d274` |

The previous exact 0.6 complete and blocked receipt 0.1 outputs were
independently recomputed before and after the code change and matched
byte-for-byte. Existing 0.1 CLI remains the default; the exact file-based
complete/blocked, wrong-version and forgery tests run in ordinary CI.

## Actual Longley research handoff

The [native Longley rounding evidence](LONGLEY_NATIVE_ROUNDING_EVIDENCE.md)
(#81) gives three actual interval certificate checks from the standalone
reproduced SSE/SST report. Here a generic 0.7 plan and 0.2 receipt bundle
reuse those same pinned artifacts, with no verifier changes. The adjacent
false lower bound is the first control (expected REJECTED); the subsequent
two published strict midpoint bounds depend on this control and each
other as workflow expectations, not scientific implications. The actual
three executed results are REJECTED, ACCEPTED, ACCEPTED, all with
CERTIFICATE_VALID native transport. No underlying regression solve or
whole-paper result is added.

The [plan](../examples/longley-native-rounding/receipt-plan-v07.json),
[raw report](../examples/longley-native-rounding/receipt-plan-report-v07.json),
and [receipt](../examples/longley-native-rounding/receipt-v02.json)
are the new bounded reusable handoff. No original data are redistributed.

From the AXIOM root in an authorized reviewed checkout with AXIOM installed:

```sh
PLAN=examples/longley-native-rounding/receipt-plan-v07.json
P=c70d6ff889454fdde0ea57ed6dee1e8510d600c64f062376a3a01ca2f9af9cb2
PS=d2bd2d6fa358babc382bb8c215df21cb078548168e18b1b4d7a2f01073b49982
RS=5efc61b52d24c6dfdeb52c02b8ad6ffd405662101c9a7c8635f75c5d2077b52b
R=920fa3644cdf9120ce50d8c9471363e6772ca204f22d87aad5dff782467c76c1
A=bfe6c54e83794a77acf4f26f4650879f550e3e686e0f6d64a009e1ea1154c649

python -m axiom.verification_plan "$PLAN" --root examples --plan-sha256 "$P" --plan-schema-sha256 "$PS" > local-longley-plan.json
cmp local-longley-plan.json examples/longley-native-rounding/receipt-plan-report-v07.json
python -m axiom.plan_receipt create --receipt-version 0.2 --plan "$PLAN" --root examples --plan-sha256 "$P" --plan-schema-sha256 "$PS" --report local-longley-plan.json --report-sha256 "$R" --receipt-schema-sha256 "$RS" > local-longley-receipt.json
cmp local-longley-receipt.json examples/longley-native-rounding/receipt-v02.json
python -m axiom.plan_receipt verify --receipt-version 0.2 --plan "$PLAN" --root examples --plan-sha256 "$P" --plan-schema-sha256 "$PS" --report local-longley-plan.json --report-sha256 "$R" --receipt-schema-sha256 "$RS" --receipt local-longley-receipt.json --receipt-sha256 "$A"
```

Actual initial verification output SHA-256 `72eff40f408c0d20126474a8ce0d509489d2a3c49c2768cae2d78c3bf3ab1831`, three
executed checks, zero NOT_RUN, explicit received_receipt_paths_accessed=false.
A Library consumer must independently pin the complete plan, report,
receipt and both packaged schemas, retain the literal candidate scope and
recompute this receipt using a reviewed AXIOM checkout. It must not
repurpose the receipt to promote a full scientific claim. The older source-
bound workflow remains a separately versioned source mapping contract;
the present receipt establishes exact artifact-bound native replay only.
