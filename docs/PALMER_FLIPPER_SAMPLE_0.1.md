# Recorded Palmer flipper-length sample means and contrasts (0.1)

The Library of AlexandriAI's [actual distinct Palmer flipper candidate](https://github.com/e-gnatakis/LibraryOfAlexandriAI/tree/cd5826cd5300a35d1cd1bbfc930949bb877ef6b3/examples/palmer-flipper) (#86) recomputed recorded species means. This AXIOM method independently maps those exact raw source rows to six native bounded rational assertions and one deliberate false control. It uses the original source snapshot already preserved in AXIOM at `examples/local-source-api/penguins_raw.csv`, not a duplicate copy or a new download. Source SHA-256 `144f623143c9360fd77322a4f86acb06dc198814dbd2669724c63e6457b907bd`, author package [commit 8957207b78d6ccd1b4654a9dd9c9041b657478ab](https://github.com/allisonhorst/palmerpenguins/blob/8957207b78d6ccd1b4654a9dd9c9041b657478ab/inst/extdata/penguins_raw.csv), package metadata as documented in Library declares CC0; no independent legal clearance or field replication is claimed. Library result SHA `1be17f8307e75dcdc31b737c250d0a7bc0ebd0264c9e6ba4f978af5bda87629e`.

## Distinct sample scope

Do not confuse this with the existing body-mass-by-sex complete-case method. Include every row with positive integer `Flipper Length (mm)`; exclude **only** literal NA flipper length. Missing sex and unrelated measurements are not exclusion criteria. Validate the exact raw header and unit, bounded row widths, strict CSV quoting (shared existing lexical implementation), valid study/species/sample/individual identities, no duplicate sample or individual IDs within study and species, exact sex flag for counting missingness, and flipper value syntax for **all** rows. Irrelevant measurements are not interpreted or imputed. The public verifier pins the exact original fixed source revision, claim, canonical archived assertion and existing rational assertion schema. A changed row cannot silently become the known original source, even if repinned. The strict parser helper is separately tested with altered CSV but is not by itself source verification.

The [independent preimplementation oracle](../examples/palmer-flipper/frozen-oracle.json) SHA `4a4a4d284ed205140dc83cc855d2e0dea39090c4fa45fc8ca376a55fbb8bf47a` used a separate CSV DictReader and exact integer cross-products, froze counts, means, contrast claims and text assertions independently of AXIOM checker. Actual result: 344 total, 342 included, missing flippers PAL0708 Adélie sample4/N2A2 and PAL0910 Gentoo sample120/N38A2. Nine retained missing-sex rows (5 Adélie, 4 Gentoo). Equal weights, no adjustment for age/year/island/sex or sampling design.

| Species | Source | Included | Sum (mm) | Exact mean (mm) |
|---|---:|---:|---:|---|
| Adélie | 152 | 151 | 28,683 | 28683/151 |
| Chinstrap | 68 | 68 | 13,316 | 3329/17 |
| Gentoo | 124 | 123 | 26,714 | 26714/123 |

## Typed verification

Closed `AXIOM-PALMER-FLIPPER-SAMPLE-CLAIM/0.1`: `format`, `claim_id`, `metric` (`mean` or `contrast`), `unit` exactly `mm`, `minuend_species` (exact recorded name), `subtrahend_species` (null for mean or distinct exact species for contrast), `source_sha256` fixed source revision, `expected_mm` reduced bounded rational `{num,den}`. Contrast is minuend mean minus subtrahend mean. Source, claim, archive and existing assertion schema independently pinned. Compile exact singleton domains of sample sums and rational coefficients 1/n and −1/m. Require byte-for-byte equality with independently pinned canonical archived assertion. Actual native finite rational verifier evaluates that one assignment and accepts the asserted equality or provides a direct counterexample. No hidden premise, extrapolation or general theorem. The `verify_bytes` method uses caller-supplied bytes only; the module CLI reads only explicit local caller paths and the fixed packaged schema; no server, process synthesis or network fetching. No extra installed entrypoint.

Actual checks (all stored under [examples/palmer-flipper](../examples/palmer-flipper/)):

| Claim | Exact expected (mm) | Native status | Raw report SHA-256 |
|---|---:|---|---|
| adelie-mean | 28683/151 | ACCEPTED | `69c6e5584ced054c16b397d94d3956bba14457a6d08b83fb7dfc8d70f384a397` |
| chinstrap-mean | 3329/17 | ACCEPTED | `e18c8e0189fd8e47d3170de317f459864f5df76abae96b818bc70edc14e3f68c` |
| gentoo-mean | 26714/123 | ACCEPTED | `5486c9c42ae97ee305378940c88b5847c5fdd9228cc9bf5cae4da9d8c66efba1` |
| chinstrap-minus-adelie | 15068/2567 | ACCEPTED | `38a049ae66d16db8faae2f2bf4cde97d9939a795a1156088488d5c2127e4acdd` |
| gentoo-minus-adelie | 505805/18573 | ACCEPTED | `0b7fa84056b4cf91b848b2ddb83b22df1f60c9a7951b876444276f18944b8965` |
| gentoo-minus-chinstrap | 44671/2091 | ACCEPTED | `e1afd3732956a760b9d0c55d9c6ee44abece5fab817c7eda935404aab1604d92` |
| gentoo-minus-chinstrap-false | 44673091/2091000 (deliberate +1/1000 mm) | REJECTED | `f7c1eee7260997e97b58c02606afe6fd2121284f9bfaf89caf6301824de67eda` |

```sh
python -m axiom.palmer_flipper \
  --claim examples/palmer-flipper/gentoo-minus-chinstrap-false-claim.json \
  --claim-sha256 4e56a9dbc66f555ad2d50741279ce1c8e61093e20dd7fc52885370fafa0c4b97 \
  --source examples/local-source-api/penguins_raw.csv \
  --source-sha256 144f623143c9360fd77322a4f86acb06dc198814dbd2669724c63e6457b907bd \
  --assertion examples/palmer-flipper/gentoo-minus-chinstrap-false-assertion.json \
  --assertion-sha256 05524770c903fbf0fb903c0d1ccf5a232f3ac3567d8b82e182b127f3ab388144 \
  --assertion-schema-sha256 7af8427855059ffa150dd057cf32e2198d0b5e9b6d8dcd29dccee7504c756e73 \
  --expect-status REJECTED \
  --compare-report examples/palmer-flipper/gentoo-minus-chinstrap-false-report.json \
  --report-sha256 f7c1eee7260997e97b58c02606afe6fd2121284f9bfaf89caf6301824de67eda
```

Exit zero means the independently expected status and optional exact report match (including a genuine refutation). Malformed/mismatched input exits 2 without a report. Tests execute all seven actual finite rational checks, independently rederive sample arithmetic, verify exact report parity and in-process CLI, and reject repinned altered source, missing/duplicate identities, invalid units/values/quotes, mismatched archive/schema and unreduced rational claims. This is sample arithmetic on recorded rows only; no population inference, missingness correction, scientific significance, new field measurement, causal claim, scientific truth, canonical admission or automatic authorization.
