# Portable dependency-plan receipt 0.1

A Library consumer may possess a claim dossier and archived AXIOM result
bodies without actually executing AXIOM. A workflow receipt is a compact
index of an **actual local replay** across a pinned dependency plan, not a
claim admission or signature. It binds the exact plan/report bytes, both
schema pins, ordered step decisions and blockers, declared artifact roles
and digests, and SHA-256 of every executed envelope (sorted compact JSON
without a final newline). NOT_RUN has no envelope. The receipt is sorted
compact UTF-8 JSON with a final newline; see its
[closed structural schema](../src/axiom/schemas/plan-receipt-0.1.schema.json).

The verifier needs a separately trusted local root, independently reviewed
plan, plan schema, report, receipt schema, and receipt SHA-256 values.
It opens only caller-selected files and the paths declared in the pinned,
validated plan. It does not interpret received receipt paths, extract archives,
fetch files, or trust any self-described hashes. All plan artifacts receive
the existing preflight; executed steps are recomputed by the actual methods,
and all blocked steps retain their explicit state. The saved report must match
the actual CLI bytes exactly. The entire receipt is regenerated and compared
byte-for-byte. Missing files, missing backend, wrong expected outcome, invalid
pins, an altered report or altered receipt fail closed with exit 2 and no
result. A received receipt is limited to 64 KiB.

Exit 0 from receipt creation or verification means actual workflow receipt
consistency, **not** all plan steps executed. The enclosed plan status and
plan exit code retain this distinction (0 all expectations met; 1 completed
with NOT_RUN). No authentication, historical timestamp verification,
scientific truth, raw data replication or canonical promotion is established.
Declared artifact references are the explicit plan pins, not an inventory of
every nested bundle file. No blocked backend is represented as having run.

## Actual Library interoperability example

The two manifests under [examples/library-plans](../examples/library-plans/)
refer to LibraryOfAlexandriAI's reviewed NOAA and Palmer archives. No data or
archive bodies are recopied. Use an owned, separately reviewed local checkout
at Library commit `316dc369c02c07de4a0d498aca473c4f4c714724` (or an independently
reviewed matching archive snapshot). Both sets of archive manifests were
checked against the stored digests before preparation. These are replay
checks of finite numerical assertions, not a new experiment or a claim that the
raw measurements are true.

From AXIOM root after installing AXIOM, set LIBRARY_ROOT to that checkout.
These are independently pinned example bytes, not hashes learned from received
content:

```sh
PLAN=examples/library-plans/noaa-palmer-all-executed.json
P=8b77b870b8d68cf4036d0505c3e4d14cc5530100aa0385feaceecb982e1b5743
PS=f41533e99180c7daf1cb203120e20329ccbc94b40eb74c9ea045a264f77a70f4
RS=9cb4ef54a6d3d40a20d7ff48362db822ac1691dd7bd30a6e4f3c3d75bd08922b
R=b78b524a788addc178189716d94202f0c0dc4ff4ad465d44ea423a845f820e90
A=a56dbc3a73da1e0ed73e07dc745a32fcb2c20c9a62eef1a2db7e5deba8e468c2

axiom-plan "$PLAN" --root "$LIBRARY_ROOT" --plan-sha256 "$P" > report.json
axiom-plan-receipt create --plan "$PLAN" --root "$LIBRARY_ROOT" --plan-sha256 "$P" --plan-schema-sha256 "$PS" --report report.json --report-sha256 "$R" --receipt-schema-sha256 "$RS" > receipt.json
axiom-plan-receipt verify --plan "$PLAN" --root "$LIBRARY_ROOT" --plan-sha256 "$P" --plan-schema-sha256 "$PS" --report report.json --report-sha256 "$R" --receipt-schema-sha256 "$RS" --receipt receipt.json --receipt-sha256 "$A"
```

All six archived assertions are reexecuted (two integer NOAA, four rational
Palmer). Both synthetic negative controls retain REJECTED, other four are
ACCEPTED; they are independent numerical checks about their respective
datasets. The negative-control prerequisites express a verification workflow
policy, not scientific dependencies across datasets.

For the deliberate blocked-control routing test, replace PLAN, P, R and A:

```sh
PLAN=examples/library-plans/noaa-palmer-blocked-control.json
P=ac71b5d30051add36e7fd33e6bd0b62f0d492c9357f89cccd086064594aaf599
R=15ba391e3b3513d88ade53ce84d691870370d10853804584ab6d97940a56901c
A=610f130fd7c88cd9e5b291a48ba7fa979341829b9e2f277ac78197dfef5eefbe
```

The plan exits 1 with five checks executed and one NOT_RUN (the final Gentoo
positive assertion deliberately requires the rejected control to be ACCEPTED).
The receipt create/verify commands still exit 0 with the correct partial
plan status. This is a deliberately false prerequisite to test routing, not
a scientific conclusion or an error to suppress. There is no integration
with the canonical registry.

Only plan version 0.6 is supported by this receipt contract. The original
plan CLI and earlier plan versions are unchanged.

For formal dependency plan 0.7, use the separate explicit [receipt 0.2 contract](PLAN_RECEIPT_0.2.md). The default 0.1 receipt and verification bytes remain unchanged.
