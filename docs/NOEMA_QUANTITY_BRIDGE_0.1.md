# Literal reported quantity bridge 0.1

NOEMA and AXIOM remain independent. This experimental boundary adapter
accepts only a three-record normalized NOEMA-DISCOURSE/0.2 projection
(scope, source, claim in that order), not arbitrary wire, a dynamic ledger
or natural-language interpretation. It checks exact field sets, distinct
record IDs, declared speakers, order, scope and one matching evidence
reference. Only a Library reported/certain claim with exact not-stated
uncertainty is supported; certainty here is about the report, not physical
truth, and not-stated is not zero uncertainty. Unknown and ranges are
rejected rather than silently discarded. Exact reduced rational decimal
strings only. Actor identity is not authenticated.

Two literal reviewed profiles, not an open-ended metric translator:

| Context | Scope / metric / subject | Unit |
| --- | --- | --- |
| palmer | palmer-adelie-complete-male-female / sample-mean-body-mass-difference / Adelie complete male minus female | g |
| noaa | noaa-annual-1980-1989-vs-2010-2019 / annual-mean-co2-difference / 2010-2019 minus 1980-1989 equal-weight published annual means | ppm |

The source URL and independently pinned published report bytes must match
the reviewed profile; no URL is opened. Verify the exact reported field
and raw source digest from the report. The NOAA profile alone has an
explicit exact ppm to millippm conversion (multiply by 1000, require an
integer). No unit guessing or general conversion. Build the literal typed
claim and require exact equality to the independently pinned reviewed
claim bytes. Then execute the existing annual/Palmer raw source arithmetic
mapping and finite checker, independently pinning all inputs and schemas.
A true report binding without the actual raw-source check does not pass.

## Provenance

Both supplied normalized JSON files were actually exported by
NOEMA's Python decoder at exact revision fd58ae299d4b4b6663f381c36595d98ae73b83f0
using experiments/discourse-02/quantity_cli.py decode.
The Palmer source declaration is the existing published demo wire
(demo_palmer_quantity.py). NOAA is a separately authored explicit
declaration of the annual contrast from Library's pinned report; it is
not an existing original NOEMA demo or an inferred paraphrase.

```text
(hello NOEMA-DISCOURSE/0.2 noaa a b)
(scope s1 b sample noaa-annual-1980-1989-vs-2010-2019)
(source e1 b https://raw.githubusercontent.com/e-gnatakis/LibraryOfAlexandriAI/316dc369c02c07de4a0d498aca473c4f4c714724/data/noaa-co2/result.json)
(claim c1 b Library reported s1 certain (quantity annual-mean-co2-difference "2010-2019 minus 1980-1989 equal-weight published annual means" (rational 26939 500) ppm (uncertainty not-stated)) (evidence e1))
```

This adapter has no runtime NOEMA dependency and does not attest that any
received normalized projection actually originated in NOEMA. The
independent normalized digest binds the reviewed projection bytes only.

## Actual independent replay

Use caller-owned Library commit
316dc369c02c07de4a0d498aca473c4f4c714724 or reviewed matching snapshot
and AXIOM root. Set LIBRARY_ROOT accordingly. All example pins are explicit.

```sh
axiom-noema-claim \
  --normalized examples/library-plans/noema-palmer-adelie.json \
  --normalized-sha256 f8568e2a3b620794d97d3e25e103bfe908e1505061c5d33e882bdff57dd79e2b \
  --reported-source "$LIBRARY_ROOT/data/palmer-penguins/result.json" \
  --reported-source-sha256 561ad242c3a9ddca36c864307bea7f1a0fd03afea3a9ca9092f3a98243de45fb \
  --claim examples/library-plans/palmer-claim-adelie-accepted.json \
  --claim-sha256 705d6ce4614dfa51c62331e770fc74f4edb84aa27761359a215f84327e854f09 \
  --source "$LIBRARY_ROOT/data/palmer-penguins/penguins_raw.csv" \
  --source-sha256 144f623143c9360fd77322a4f86acb06dc198814dbd2669724c63e6457b907bd \
  --assertion "$LIBRARY_ROOT/experiments/rational-palmer/archive/adelie-accepted-assertion.json" \
  --assertion-sha256 9f66de6c963857114f90ba2aca170b1c932a4d7918a383cee7e4bafb73798f5b \
  --mapping-schema-sha256 c534502d081871e1fdaca95bbab9abd5bb30e5a4483ac335f83a2e78d82bb14a \
  --assertion-schema-sha256 7af8427855059ffa150dd057cf32e2198d0b5e9b6d8dcd29dccee7504c756e73
```

Actual result body SHA-256:
52f2eddf62a7312fd81c192c98c424703748942e79080bebef98b9ccf7890459.
Exact 49250/73 g, typed claim and independently compiled archived assertion
match bytes, rational finite checker ACCEPTED.

```sh
axiom-noema-claim \
  --normalized examples/library-plans/noema-noaa-annual.json \
  --normalized-sha256 38d89146bca1fb199f212a16f92aa13426697b17bdfa8b0ccf76d8c65647ae4a \
  --reported-source "$LIBRARY_ROOT/data/noaa-co2/result.json" \
  --reported-source-sha256 21092c7eb3e503aec589a4e7628ebc47b2995d2d2f247e51d751ecef86290faa \
  --claim examples/library-plans/noaa-annual-claim-accepted.json \
  --claim-sha256 5f71b62823486674aeabf0e5efa55c099b14deabcea92dc4252e2432ebac7a65 \
  --source "$LIBRARY_ROOT/data/noaa-co2/co2_annmean_gl.csv" \
  --source-sha256 7b40c6d4f208baa44259e6baafaaa3f878c6e51db3dd77b08055379f35ad0d7c \
  --assertion "$LIBRARY_ROOT/experiments/finite-noaa/archive/accepted-assertion.json" \
  --assertion-sha256 eda2c0e3f5da54a91b1cd70dbdbfc633548a8eeb0f599c3a5e0c652bba154c81 \
  --mapping-schema-sha256 d1ff13f2ef38a1fb79557de91764e8c7eba730654a7b481abb9500ffd2bb4035 \
  --assertion-schema-sha256 1af292a1c72d4835797201d6a86a4013ac63edf5ff5125ab8e6de82ab5117129
```

Actual result body SHA-256:
86a49b84202b5eaf8e53116c3c28781d5c17b60bc7969351cede6e87b4e0a8fe.
Exact 26939/500 ppm maps to 53878 millippm; source mapping and finite
checker ACCEPTED. Any unsupported or mismatched input exits 2, no report.
Neither result establishes scientific truth, canonical admission, raw
measurement replication or authorization. No source data copied.
