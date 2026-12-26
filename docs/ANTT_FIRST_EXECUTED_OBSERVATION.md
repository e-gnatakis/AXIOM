# First executed AnTT trusted-fixture comparison (26 December 2026)

This is the actual execution follow-up to the separately versioned
[original experiment design](ANTT_TRUSTED_FIXTURE_EXPERIMENT.md) (#79).
The later [research-base review](RESEARCH_BASIS_2026-12-26.md) recorded that it
had not yet run at that earlier checkpoint; do not rewrite that historical
observation. The owner subsequently manually dispatched the fixed experiment.
The first run produced the bounded positive and negative-control evidence
below. No supported production backend, generic translation from Lean,
arbitrary proof archive checking, or scientific verdict is introduced.

## Exact execution and source pins

- Owner-dispatched [run 51921719426](https://github.com/e-gnatakis/AXIOM/actions/runs/51921719426),
  [job 160530275111](https://github.com/e-gnatakis/AXIOM/actions/runs/51921719426/job/160530275111),
  completed successfully. Resource preflight, pinned source fetch, exact
  checker build and fixed test stages all completed successfully.
- Execution source was AXIOM commit
  `6bab8a86209f77a65c2bfa5748bfdebdbeb9f878`, not the later record commit.
  The exact [workflow](https://github.com/e-gnatakis/AXIOM/blob/6bab8a86209f77a65c2bfa5748bfdebdbeb9f878/.github/workflows/experimental-antt.yml)
  Git blob `179d1ab9cd9982304972bc049e333ea93d74eb22`,
  SHA-256 `1d7fba2665589a3dd92c1092b91882de03326e4bafc98809d4d2dcbbb649e2e8`.
- Actual public upstream commit
  [3237c1496bb7566637d2bacf51c67d8c984d4e56](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56/antt)
  was fetched and detached; five metadata-file hash checks matched, including
  license, notices, Cargo manifest, lock and pinned toolchain. Cargo.lock matched
  again after build. The independent internal reviewer also re-obtained the five
  source files from official pinned upstream and checked all their hashes.
- Actual runner Ubuntu 24.04.5 LTS, image 20261129.29.1, x86-64/at least four
  logical CPUs preflight passed. Observed available memory 15,504,520 KiB and
  available storage 88,968,968 KiB at preflight. Token permissions reported
  metadata read. This is a bounded standard public runner, not network
  isolation or a hardened sandbox for untrusted source.
- Rust nightly-2026-08-15 (actual rustc 1.99.0-nightly commit
  `d453bdd8f092d099bc336f0bda4163f809ad18e0`, LLVM 23.1.0; Cargo
  1.99.0-nightly eb98b54bc). The locked dependency fetch and locked/offline
  release compilation completed; reported compilation time 15 min 18 s.
  Runner-reported SHA-256 of built AnTT:
  `cf4ee83eb03ef00a6537f0ec698e2fa2f28a70027bc0c26902fcddf4158c8014`,
  slow checker:
  `ab9f0484c48d996fd5dbb81953094780cf0e464871c521ed089f71c7cb846e0b`.
  These are logged build observations, not independently retained binaries,
  a verified reproducible build, or a full dependency security assessment.

Both project manifests have SHA-256
`880abcd39230ead0bf794d491e5dcffc008b92a2d21bf34606eb5c43bb921632`;
positive and negative fixed source SHA-256 respectively
`5b22c15425849191d56a57d54c0f93ce40e77b3927965dac39446db047ccd0a2`
and `3a8d8e3f76a30a3b1c910639e89386cdc354fff1ac633e0c06f9325f0c3cdb90`.
Both match an independently reconstructed fixture from the pinned workflow.
The two tests used separate newly created cache directories.

## Actual bounded positive and negative outcomes

The positive fixed self-authored source claims n+0=n for natural numbers
and supplies reflexivity. Fast checking returned 0, with one admitted
declaration, zero rejected, zero holes. In the slow **proved** kernel
recheck, exit 0 and the named elaborated statement appeared in actual output:

```text
"axiomfixture.nat_add_zero" : (n : "std.Nat.ℕ") → "std.Path.◌≡◌" {0} "std.Nat.ℕ" ("std.Nat.◌+◌" n "std.Nat.zero") n
```

The full printed type dependencies were reviewed: Nat has zero and suc
constructors; its printed addition eliminates the second argument with n as
the zero-case result and successor of the recursive result in the
successor case. The printed equality alias reduces to cubical Path. Thus
the displayed target is the intended natural-number right-zero addition
identity in this theory. The kernel checked 8 modules and 1159 items; the
target rests on 6 other items, no enabled native extensions, zero items that
took answers from native code, no axioms listed; the final line was
`passed`. The output is not an independent mathematical equivalence proof
between this AnTT theory and Lean.

The deliberately wrong source uses the same reflexivity body for n+0=suc n.
Fast checking returned 1 and reported an explicit TypeMismatch in named
definition nat_add_zero (source 4:18). The normalized expected type was
Path ℕ n (suc n), while the found type was Path ℕ n n: zero admitted, one
rejected, zero holes. Slow checking returned 1, reporting the named
definition absent and the inputs not whole because the module contains a
non-admitted declaration. This is **absence of the rejected target from
the fresh cache**, not an independently checked disproof of the false
statement; it is not a generic error, timeout, or successful opposite proof.

## Evidence integrity and review

Two internal reviewers inspected the actual full decoded job output rather
than an echoed shell command or green workflow alone. The 26,847-byte
UTF-8 decoded connector text SHA-256
`dbcaa714a9e0a7590c033dffa7e0c634f381065159cc441ecec260eadc6e70db`.
This labels the decoded connector response, not an archived GitHub ZIP.
Each reviewer independently reconstructed the four proof-log texts by
removing GitHub's timestamp prefixes and the later duplicated diagnostic
grep lines. All four reconstructed byte streams matched the original
runner-reported SHA-256 exactly:

| Stage | Bytes | Original SHA-256 |
|---|---:|---|
| Positive fast | 426 | `c9c294e4c3e868595c4af6f8c8c8253df403d8a70232ab8ed76d882f19b0c368` |
| Positive slow | 1102 | `c84e7bec8c19841517b19a340cb6f73c8ffb1a88100e94beb3cc494ef2dd91a7` |
| Negative fast | 571 | `2fb75b008af256609df794135d0c87230a2302e619ff6f288f0df60ebccb707f` |
| Negative slow | 728 | `5d74533195b653b5e829e085c732d298eb659c21e9db835fc8b801f820dec2f0` |

The [normalized research observation](../research/antt-trusted-fixture/run-51921719426.json)
SHA-256 `b072b1319825964d6126cd5b4284f67981eb88ca78e0a3a498a1f1af5b087f66` records these facts, exact sources, bounds and
limitations, without archiving raw logs, runner paths, credentials,
binaries or upstream library source. It is not a native AXIOM report,
a signed provenance attestation, a common verification record, or an
automatically admissible scientific result.

The second user-dispatched [run 51921728060](https://github.com/e-gnatakis/AXIOM/actions/runs/51921728060)
was in progress when this first result was prepared; its outcome is not
included, and no retry, dispatch or cancellation was performed by this
review. Its eventual result should be evaluated separately, not inferred
from this one.

## What this establishes and does not establish

The first actual execution establishes that the pinned AnTT fast checker
accepted a simple explicitly scoped theorem, its distinct slow checker
rechecked the exported positive terms in a fresh-cache workflow, and
the specified incorrect proof was refused with the expected diagnostic.
This supports retaining the opt-in AnTT comparator as **experimental
research**. It does not establish an independent proof assistant
implementation: the checkers share implementation ancestry, serialization
and toolchain trust. The upstream [proved kernel contract](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/antt/docs/kernel/proved.md)
describes the unpublished Lean-translated soundness proof and what it
does not cover. The [core-checker contract](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/antt/docs/core-checker.md)
requires the same review of statement and assumptions performed here.

No full Rattle compiler bootstrap was executed, no supported general AXIOM
AnTT backend or new native entry point is created, no scientific truth or
canonical knowledge admission is established, and the separate isolated
Lean archive/security/release gates remain unchanged. The owner-only
manual workflow and its resource and isolation limits remain unchanged.

For the later completed second run and its behavior/build comparison, see
[the separate second executed observation](ANTT_SECOND_EXECUTED_OBSERVATION.md).
