# Second executed AnTT trusted-fixture comparison (26 December 2026)

This is the separate observation following the first successful
[executed trusted-fixture experiment](ANTT_FIRST_EXECUTED_OBSERVATION.md)
(#82, first run 51921719426). The second already-owner-dispatched run was
in progress when that earlier record was written. It has now completed.
No new dispatch, cancellation, retry, workflow edit or arbitrary proof
execution was performed in order to obtain this comparison.

## Exact second run

The actual [second run 51921728060](https://github.com/e-gnatakis/AXIOM/actions/runs/51921728060),
[job 160535695230](https://github.com/e-gnatakis/AXIOM/actions/runs/51921728060/job/160535695230)
completed successfully. Resource preflight, pinned source verification,
checker build and the fixed positive/negative test stages succeeded.
Execution source remains AXIOM `6bab8a86209f77a65c2bfa5748bfdebdbeb9f878`,
the exact [workflow](https://github.com/e-gnatakis/AXIOM/blob/6bab8a86209f77a65c2bfa5748bfdebdbeb9f878/.github/workflows/experimental-antt.yml)
Git blob `179d1ab9cd9982304972bc049e333ea93d74eb22`,
SHA-256 `1d7fba2665589a3dd92c1092b91882de03326e4bafc98809d4d2dcbbb649e2e8`.
The actual upstream [source](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56/antt)
remains `3237c1496bb7566637d2bacf51c67d8c984d4e56`, with all five
metadata pins matched and Cargo.lock checked again after build. Same
Rust nightly-2026-08-15, rustc 1.99.0-nightly commit
`d453bdd8f092d099bc336f0bda4163f809ad18e0`, Cargo 1.99.0-nightly
eb98b54bc, Ubuntu 24.04.5 / runner image 20261129.29.1.
Preflight observed 15,514,648 KiB available RAM and 88,962,488 KiB
available storage. The actual compilation completed in **12 min 03 s**
(first run 15 min 18 s). The fixed project and fixture SHA-256 values
match the first run's archived record exactly.

Positive fast exit 0 again shows one admitted declaration, zero rejected,
zero holes. Positive slow proved-kernel exit 0 again checks 8 modules and
1159 items; the printed named theorem is the same natural right-zero
addition identity and its printed Nat, addition and Path definitions are
unchanged. Six target dependencies, no enabled native extensions, zero
native answers, no axioms, final `passed`. The deliberately wrong proof's
fast exit 1 again reports a TypeMismatch: normalized expected
Path ℕ n (suc n), found Path ℕ n n, zero admitted and one rejected.
Negative slow exit 1 again explicitly reports named definition absent
from incomplete input. It did not independently verify a refutation of
the rejected source. Both checks are fixed trusted-input fixtures.

## Full proof log comparison and build limitation

The actual decoded connector text SHA-256
`e1a42c04ceffe4f7abcbbbebb3d97528b7a789d8b49670bacc5090465cc93648`
(26,846 UTF-8 bytes, 330 lines) was independently checked by two internal
reviewers. As with the first run, all four individual proof-log byte
streams were independently reconstructed from the timestamped CI output
and matched the original runner-reported SHA-256 exactly:

| Stage | Bytes | Second original SHA-256 |
|---|---:|---|
| Positive fast | 426 | `7bd729459c5df47e263cd5065e789596a1d8556503078982493caaaca19bb146` |
| Positive slow | 1102 | `6d94322d4fc27af454eff9fbb695dd0af316b21fb1f52132c54179f96ff37fb7` |
| Negative fast | 571 | `6bb8b381cfd5d6c43fe2b60e1e02c900000000177d3a3fcdb3f5b03f043d6fb7` |
| Negative slow | 728 | `de1832afe0d6e05e957402ad2867c4c99cde24c588c3c7572b962d04248f3912` |

For each whole proof-log text, comparison with the first run matched
**after only replacing printed elapsed durations and random cache
directory suffixes**. All four raw proof-log hashes differ, as expected
for these observed runtime fields. No theorem, diagnostic, dependency
count, axiom, or other semantic line had to be removed or changed to
obtain the matching normalized text.

The reported built binaries also differ:

| Built tool | First reported SHA-256 | Second reported SHA-256 |
|---|---|---|
| antt | `cf4ee83eb03ef00a6537f0ec698e2fa2f28a70027bc0c26902fcddf4158c8014` | `53f95ea08f17aef131a7fde69d5d6454e97aac1654556b621ebfde3b280fae3d` |
| antt-core | `ab9f0484c48d996fd5dbb81953094780cf0e464871c521ed089f71c7cb846e0b` | `ae3d71fedca66c2726389497fbf188b58f3f9f57fb579f50496e629434b3c3f4` |

Consequently the fixed behavior is corroborated by two separately
dispatched builds of the same pinned source and toolchain, but
**byte-reproducible binaries are not established**. The cause of the
differing binary hashes was not investigated; the actual binary bytes
were not retained or independently rehashed. Do not equate agreement of
these proof results with build reproducibility or an independent proof
assistant implementation.

The [normalized second research observation](../research/antt-trusted-fixture/run-51921728060.json)
SHA-256 `04c60a268b491a381ab033f300462682ffd075b30ebb42ff8d1d22d9c1e3fb5c` records the actual facts and comparison without
redistributing raw runner paths, job/proof logs, binaries or upstream
implementation source. It explicitly references the first observation
digest `b072b1319825964d6126cd5b4284f67981eb88ca78e0a3a498a1f1af5b087f66`.
Neither observation is a native AXIOM profile result, a signed attestation,
common verification record or automatic scientific admission.

The constraints from the first record remain: upstream slow-checker
soundness proof is unpublished and shares trusted components with its
fast checker; no independent solver equivalence, arbitrary proof or
archive safety, network-isolated production service, full Rattle compiler
build, or scientific truth claim. The only observed repeated result is the
fixed trusted natural-number identity and specified negative control.
