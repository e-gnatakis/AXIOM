# Source-bound dependency workflow 0.1

A portable plan receipt establishes fresh replay of pinned assertions but
does not itself establish that the assertion matches the source data. The
source-bound plan adds a pinned [binding manifest](../src/axiom/schemas/source-bound-plan-0.1.schema.json)
between each existing dependency plan 0.6 step and a supported typed
source mapping (annual NOAA or Palmer complete-case arithmetic).

Every step must have exactly one binding, with matching method, assertion
digest, claim identity and schema pins. Only the two supported archive
replay methods with AXIOM-local claim IDs are accepted; no generic natural
language claim, executable recipe or unbound step. A separate caller-owned
claim root contains reviewed typed claim specs; the local artifact root
contains source and archive bytes. Roots, manifest, plan, plan schema
and binding schema are caller-pinned. Relative paths in the independently
reviewed input manifests are checked for traversal and links; **no received
report is parsed or followed**.

Every binding's raw source and claim is validated, its exact mapping
recomputed, and the compiled assertion matched byte-for-byte against the
pinned archive **before any backend method executes**, even when a step
will later be NOT_RUN. The original dependency plan then runs normally
with the same order, actual backend envelopes and execution status.
Mappings are checked again after execution to catch changed local inputs.
The report clearly distinguishes source mapping validation from actual backend execution and binds the SHA-256 of the original canonical plan CLI report bytes.
No blocked backend is represented as having run; there is no canonical
admission, raw field replication, authentication or scientific truth claim.
Trusted caller-owned local directories are required; this is not a
concurrent hostile-filesystem isolation service. A changed pin is an error;
if a caller intentionally accepts new independent pins, this does not
authenticate the source.

## Actual Library replay

Use caller-owned Library commit
`316dc369c02c07de4a0d498aca473c4f4c714724` or reviewed matching snapshot.
From AXIOM root after installation set LIBRARY_ROOT to that checkout.

```sh
CASE=all-executed
P=8b77b870b8d68cf4036d0505c3e4d14cc5530100aa0385feaceecb982e1b5743
B=5a9797d81f184d3478b41132e26e4f7305a6ccb0d34f788f27047db95243deef
PS=f41533e99180c7daf1cb203120e20329ccbc94b40eb74c9ea045a264f77a70f4
BS=2ffa7ae8d58d75b005ea2103ac5cd473f8c759aaea05685305033527e189209f
R=1554c9243416ddc23f9421e5ce3aced7e6994579e080ed9e77696eed556867c5
axiom-source-plan --plan "examples/library-plans/noaa-palmer-$CASE.json" --plan-sha256 "$P" --plan-schema-sha256 "$PS" --bindings "examples/library-plans/noaa-palmer-$CASE-bindings.json" --bindings-sha256 "$B" --binding-schema-sha256 "$BS" --root "$LIBRARY_ROOT" --claim-root . > source-report.json
```

Actual six mappings, six executed archive checks (two NOAA finite, four
Palmer rational), two expected negative controls remain REJECTED, other
four ACCEPTED. Exit 0. Repeat same command with `--compare-report source-report.json --report-sha256 "$R"` and no redirection to that file:
all source mappings and actual eligible backends rerun, exact bytes must
match.

For the deliberate blocked-control fixture set:

```sh
CASE=blocked-control
P=ac71b5d30051add36e7fd33e6bd0b62f0d492c9357f89cccd086064594aaf599
B=5369016d5774c2a457b4454e99dba15e3cd0124911a886d54068939aa540abd4
R=216734f2295d94e287e11731a9701f43f0a93e44b1cffc4b41047a13cf13e141
```

The same command maps six assertions but executes only five archive checks.
The final Gentoo positive assertion maps correctly but its backend state
is NOT_RUN, because the explicit prerequisite expects ACCEPTED from the
negative control that actually yields REJECTED. Exit 1, preserved also on
exact report replay. No scientific inference follows from this routing
test. Invalid binding, pins, source, backend expectation or report exits 2
without output. Source and archive bytes remain in the Library root; they
are not copied into AXIOM.
