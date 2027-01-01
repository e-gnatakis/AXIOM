# Explicit local Carcara proof check (0.1)

This profile is separate from AXIOM check plans 0.1–0.7, their receipts, and the local HTTP API. It does not generate proofs, solve SMT formulas, choose a backend automatically, or infer a scientific claim. The caller deliberately opts in to running the fixed official Carcara 1.2.0 Linux x86_64 executable. It is not bundled or downloaded by AXIOM. Obtain the official release through a trusted channel, independently review its identity and the exact problem/proof bytes, and preserve the expected SHA-256 values separately.

The accepted binary is the official `carcara-linux` release asset, size 4,396,064 bytes, SHA-256 `37fa4204911ea77c9a450fd4585cf9c434fc479b4b7cb572fae496102e6c9773`. Release: https://github.com/ufmg-smite/carcara/releases/tag/carcara-1.2.0. Matching the pinned bytes does not authenticate the publisher or prove checker soundness.

Plan format `AXIOM-CARCARA-LOCAL-PLAN/0.1` is manually validated (no packaged JSON Schema in this revision). Provide exactly format, plan_id, method (`check-carcara-1.2.0-linux-amd64`), expected_verdict, and artifacts. Artifacts must contain exactly executable, problem, proof; each is a local root-relative path and lowercase sha256. Use independent pins, not hashes copied from an untrusted incoming request.

```sh
axiom-carcara-plan --allow-carcara --root REVIEWED_ROOT --plan PLAN.json --plan-sha256 INDEPENDENT_PLAN_SHA
```

For replay, add `--report REPORT.json --report-sha256 INDEPENDENT_REPORT_SHA`. The report is pinned before execution and compared byte-for-byte to a fresh projection. No received report paths are followed. The command accepts no arbitrary checker, command, solver, or extra checker flags. Executable and inputs are held in sealed Linux anonymous file descriptors; each problem/proof is bounded to 64 KiB, process output to 16 KiB aggregate, and wait to 10 seconds. This is not an OS security sandbox, resource isolation, or a claim that execution is safe against a hostile host. The original executable might itself have defects. Unsupported platforms or unavailable runtime facilities produce INCONCLUSIVE after input preflight.

The report `AXIOM-CARCARA-LOCAL-REPORT/0.1` records plan/artifact pins, actual checker verdict, checker acceptance, expected verdict comparison, process returncode and stdout digest; raw stderr is not part of this deterministic projection.

| Verdict | Meaning |
|---|---|
| VALID | Checker returned exactly valid, exit 0, and empty stderr. |
| INVALID | Checker returned exactly invalid, exit 1; this rejects supplied proof, never the underlying claim. |
| HOLEY | Checker returned exactly holey, exit 0 and empty stderr; never acceptance. |
| INCONCLUSIVE | Unsupported runtime, timeout, output limit or ambiguous process result; never acceptance. |

Exit 0 requires VALID and matching expectation. Exit 1 means non-accepted or expectation mismatch; exit 2 means invalid preflight or saved report disagreement. Expected HOLEY can match a test without acceptance. Scientific truth, source/producer authentication and canonical promotion always remain false. Doctor lists but does not execute this backend automatically. No third-party proof files, executable, or generated proof evidence are distributed by this profile.

### Opt-in report 0.2 (same plan)

Add `--report-version 0.2` to emit `AXIOM-CARCARA-LOCAL-REPORT/0.2`.
Specify that same version when replaying a saved 0.2 report. The default 0.1 projection and replay remain unchanged. Version 0.2 adds three fields:

- `stderr_sha256`: SHA-256 of captured stderr, or null if capture did not complete.
- `stderr_empty`: exact empty-byte comparison for completed capture, otherwise null.
- `inconclusive_reason`: null for conclusive verdicts; `UNEXPECTED_PROCESS_RESULT` for inconclusive completed capture; otherwise `UNSUPPORTED_PLATFORM`, `TIMEOUT`, `OUTPUT_LIMIT`, or `EXECUTION_ERROR` (no completed capture).

No raw diagnostic bytes are included. These fields enable checking the classification against reported digest/emptiness/returncode but do not authenticate the producer, prove the actual capture occurred, or expand the checker trust boundary. Error categories describe the local attempt, not the truth of a claim. A saved report must match the independently rerun projection exactly.
