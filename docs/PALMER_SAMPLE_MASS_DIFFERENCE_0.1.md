# Typed Palmer sample mass difference claim 0.1

This mapping derives a descriptive complete-case sample arithmetic mean
contrast directly from the pinned Palmer Penguins raw CSV, without taking
group sums or counts from a supplied analysis. The closed claim names one of
the three exact species, Body Mass (g), MALE minus FEMALE arithmetic sample
mean, NA-only exclusion if sex or mass is missing, and expected reduced
rational result in grams. No rounding, imputation, median, significance,
population or causal claim.

The fixed CSV profile requires all 17 exact columns in order; a strict CSV
reader handles quoted commas. A bounded lexical pass also rejects bare quotes, invalid closing characters, unterminated quotes and bare CR; doubled quotes and LF/CRLF are supported. Validate every row including other species.
Identity is unique (Species, studyName, Sample Number), with the three
known study labels and positive bounded numeric sample identifiers. Mass is
a positive integer gram quantity or NA; sex is MALE, FEMALE or NA.
Other columns do not determine inclusion. Reject malformed CSV, unknown
categories, duplicate samples, empty complete-case group and nonreduced
expected fractions. Source bound 256 KiB/1000 rows and bounded integer fields.
Report exclusions, missing sex, missing mass and their overlap. Derive integer
sums and counts and compile the two singleton rational domains with inverse
counts as coefficients. Compare exact sorted indented JSON with the pinned
archive assertion and execute the rational checker. A wrong expected outcome
is an error. Rejected controls retain the concrete rational witness.

## Actual Library reproduction

Use independently reviewed local Library commit
`316dc369c02c07de4a0d498aca473c4f4c714724` or reviewed matching snapshot.
No dataset/archive bodies copied. The upstream Palmer Penguins dataset
source commit is `8957207b78d6ccd1b4654a9dd9c9041b657478ab`, CC0 (Library
`data/palmer-penguins/UPSTREAM_DESCRIPTION`).

Set LIBRARY_ROOT to that checkout. From AXIOM root after installation:

```sh
S=144f623143c9360fd77322a4f86acb06dc198814dbd2669724c63e6457b907bd
M=c534502d081871e1fdaca95bbab9abd5bb30e5a4483ac335f83a2e78d82bb14a
F=7af8427855059ffa150dd057cf32e2198d0b5e9b6d8dcd29dccee7504c756e73
CASE=adelie-accepted
C=705d6ce4614dfa51c62331e770fc74f4edb84aa27761359a215f84327e854f09
A=9f66de6c963857114f90ba2aca170b1c932a4d7918a383cee7e4bafb73798f5b
STATUS=ACCEPTED
axiom-palmer-claim --claim "examples/library-plans/palmer-claim-$CASE.json" --claim-sha256 "$C" --source "$LIBRARY_ROOT/data/palmer-penguins/penguins_raw.csv" --source-sha256 "$S" --assertion "$LIBRARY_ROOT/experiments/rational-palmer/archive/$CASE-assertion.json" --assertion-sha256 "$A" --mapping-schema-sha256 "$M" --assertion-schema-sha256 "$F" --expect-status "$STATUS"
```

All four actual assertions match compiled bytes. The entire 344-row source
is validated each time. Actual complete-case results:

| Species | Male count / sum g | Female count / sum g | Excluded (sex/mass/both) | Exact difference g |
| --- | --- | --- | --- | --- |
| Adelie | 73 / 295175 | 73 / 245925 | 6 (6/1/1) | 49250/73 |
| Chinstrap | 34 / 133925 | 34 / 119925 | 0 (0/0/0) | 7000/17 |
| Gentoo | 61 / 334575 | 58 / 271425 | 5 (5/1/1) | 2848425/3538 |

Three ACCEPTED; Gentoo deliberate negative expects 1424213/1769 =
2848426/3538, one unit of 1/3538 g too high; REJECTED with actual
2848425/3538 and exact sum witness.

For the other cases, change CASE/C/A/STATUS using the following fixed pins
and rerun the command.

| CASE | C (claim SHA-256) | A (assertion SHA-256) | STATUS |
| --- | --- | --- | --- |
| chinstrap-accepted | e5c455f5e699c04f2466cf671be3ab1e893e5b8c3e3ab3eb1aea2fa8fb468be4 | e5b51545525b4b5aa1c1015ee4e3c46110c0a78e8f42124a10af373beb37e140 | ACCEPTED |
| gentoo-accepted | 641640262c75e8b504a2fcaaa35d154f02fea06c8d52977b0fa4f7b91ed315a9 | 24e3ac0b83a9082480492c071b1c374f8cfd3f9d8a7fae0954cbd7d1e7d930fb | ACCEPTED |
| gentoo-synthetic-negative | 96ba0d0229605291d575d6c5fbbcb02794dd521ba7c13c64b548b7cfc4f77303 | a74cdac19ad8dc7373c13f7adacdfc40308c211228c3d9bb6318460d78a5cee0 | REJECTED |

Expected exact report SHA-256 values, in above case order including Adelie:

- 27b1826dc4ec56ed7a478092a1e184e5e9870bf407d09ca6d9425a884a2a53ac
- 207fb6cbaced60be71b0a22c4dead3d3d330ad3b176b7b187196dbc9ada74234
- 9a47af6c8a32d794ac2aca765de76f541ba33ebf9a13bfbfdbf2c1096a0a06de
- 57afe51448d98c200e6487f7c98539e2c3052deef56370cb7110950a8e01e69e

This is sample arithmetic, not independent collection of biological
measurements, population inference, causation, significance or canonical
scientific admission.
