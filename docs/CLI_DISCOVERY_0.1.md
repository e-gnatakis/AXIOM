# Find and run the local AXIOM tools

Install the Python distribution from a reviewed checkout (`python -m pip install -e .`) or trusted wheel. A local wheel can be installed without network access if dependencies are already available:

```sh
python -m pip install --no-index --no-deps path/to/axiom_verification-0.1.0-py3-none-any.whl
axiom profiles
axiom doctor --smoke
```

The `--no-deps` command assumes compatible Python 3.10+ and JSON Schema dependencies are already installed. No hosted account is needed.

## Discover the right method

- `axiom profiles` lists the 43 explicit commands, with explicit method purpose and limitations. `--json` returns the deterministic package-owned `AXIOM-PROFILE-CATALOG/0.1` with console entrypoint targets and artifact format candidates.
- `axiom inspect FILE --input-sha256 SHA` reads only the caller's pinned regular JSON file, at most 1 MiB. It recognizes the literal format in an object (52 packaged schema formats and 6 additional known unschematized format identifiers); unknown/malformed JSON, incorrect pins and symlink leaf files fail. The command does **not** perform schema validation, discover or read paths in submitted JSON, infer claim semantics, choose a method, execute a backend or authorize a check. A malformed artifact can declare a recognized format: the native verifier still has to reject it.
- `axiom doctor` compares the installed distribution metadata against the catalog and checks each packaged schema's declared format and schema structure. It reports local package digest measurements, not independently trusted origins. Entry point metadata is not proof every command executed.
- `axiom doctor --smoke` additionally runs the following fixed package-owned examples through the actual native CLI modules in a fresh temporary directory. Sources and relevant schemas have frozen hardcoded pins. Only these trusted examples execute, never a path or command from inspected user content. Use `--json` for per-case outcome and raw report SHA-256.

| Actual fixed smoke case | Independently expected result |
| --- | --- |
| Finite integer check (three files) | ACCEPTED, REJECTED, INCONCLUSIVE |
| Symbolic polynomial identity (two files) | ACCEPTED, REJECTED |
| Whole interval and box nonnegativity | ACCEPTED for each |
| Common-domain rational function (three files) | ACCEPTED, REJECTED, INCONCLUSIVE |
| Independent rational-function certificate create/verify | ACCEPTED, REJECTED; empty-domain exit 1 issues no certificate |
| Optional Z3 contradiction | UNSAT if available; otherwise NOT_RUN_OPTIONAL_UNAVAILABLE |

13 base smoke cases plus one optional Z3 case are reported separately. An absent optional solver does not make the base install fail. Actual import availability does not authenticate the solver. Lean is explicitly NOT_EXECUTED; the tested fresh isolated archive replay is blocked on nested sandbox namespaces. Carcara is NOT_EXECUTED by doctor; its [separate opt-in proof-check profile](CARCARA_LOCAL_PLAN_0.1.md) requires an independently reviewed local binary and inputs. AnTT and Rocq are NOT_IMPLEMENTED. Doctor does not run unknown code, install tools, update dependencies or activate a network service. The exact merged #69 CI installed wheel metadata and fixed smoke cases were verified; newer rank, system, affine and bundle profiles have actual native/in-process CLI tests but are not additional fixed doctor smokes. See the [acceptance and release audit](ACCEPTANCE_AND_RELEASE_STATUS.md) for precise evidence and product boundaries.

Exit 0 from doctor means the requested local metadata/schema checks and, if requested, executed fixture checks matched their expected outcomes. It does not turn a verified REJECTED or INCONCLUSIVE status into acceptance. Exit 2 means invalid input, installation mismatch, or failed expected smoke outcome. No claim that all profiles ran or production readiness, producer identity or scientific truth was established.

## From identification to an actual check

```sh
axiom inspect examples/rational-function-identity/removable-pole.json \
  --input-sha256 b73c1aa7f14ef5ff89d88f88fe799317cc552d70efb26cba6422292f6d56ad4c
axiom-rational-function-identity examples/rational-function-identity/removable-pole.json \
  --input-sha256 b73c1aa7f14ef5ff89d88f88fe799317cc552d70efb26cba6422292f6d56ad4c \
  --schema-sha256 8fcac43800aa237b3d04b53ec2734b6e1cd4af77b1ec7ec0ca8e886355853799 \
  --expect-status ACCEPTED
```

The second command is an actual exact check of equality on the rational domain where both original denominators are nonzero. Read [its mathematical scope](RATIONAL_FUNCTION_IDENTITY_0.1.md). For other formats, choose the specific method, inspect its `--help` and independently review exact source, schema, evidence, expectations and scope. No automatic method inference.

The [updated implementation acceptance table](CHECK_PLAN_0.1.md#acceptance-criteria-beyond-this-local-prototype) separates real bounded local capabilities from unmet research, isolation, authentication and service goals.
