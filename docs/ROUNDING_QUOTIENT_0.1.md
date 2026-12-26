# Displayed rounding quotient consistency (0.1)

This bounded exact checker answers a narrow numerical question: assuming three positive displayed decimal values are independently rounded to their last displayed decimal unit, do the conservative closed rounding intervals for a quotient and its separately displayed value overlap? It neither estimates measurement uncertainty nor verifies the CODATA adjustment.

## Exact source and scope

The Library of AlexandriAI's [actual CODATA candidate](https://github.com/e-gnatakis/LibraryOfAlexandriAI/tree/aea4f42156083ac2be3b6f5edc5c075e5ac7ff56/examples/codata-metrology) (#82, tree `a775e8dc6ef103730c8ed5576295a2bfdafec812`) recorded three factual numeric rows from the [NIST CODATA 2022 ASCII table](https://physics.nist.gov/cuu/Constants/Table/allascii.txt). Its exact normalized `source-values.json` SHA-256 `8bb36d6700acd5150bd36750b10b2a6a698b8e2af27993c5fb57471fabeeca1a` is preserved as the caller-owned numeric source fixture. The declared original table SHA-256 is `77fb90e66c40db3e6eb16630bc9c88e4c7c8beddbe5e71be406f2f26e3f67e67`; **the full table is not bundled or fetched/rechecked here**. Credit NIST and CODATA. SRD compilation reuse terms may apply; no blanket public-domain or license-rights assertion. Only these three factual numeric rows and Library-authored provenance metadata are carried. Source row/header hashes are declarations, not independently authenticated source bytes.

| quantity | display | exact lexical quantum |
|---|---|---|
| electron mass | 9.1093837139e-31 kg | 1e-41 kg |
| proton mass | 1.67262192595e-27 kg | 1e-38 kg |
| proton/electron mass ratio | 1836.152673426 (dimensionless) | 1e-9 |

## Method and contract

Only exact unsigned decimal text with optional fractional digits and lowercase `e` exponent is supported: no floats, signs on mantissa, leading integer zeros, noncanonical exponent zeros, implicit units or approximation. Max 24 coefficient digits, exponent magnitude 60 and quantum exponent magnitude 84, strictly positive displayed values; bound before power-of-ten allocation. Every displayed quantum is independently derived from the exact lexeme and must agree numerically with the separately declared quantum. Thus `1.0` and `1.00` are distinct display precisions. The three expected row names and units kg/kg/1 are exact, all rows and source structure validated, no missing/duplicate quantities or locators. Standard uncertainty metadata is validated as a nonnegative decimal **but not used** in interval arithmetic.

For displayed value v and last displayed quantum d, use [v−d/2,v+d/2]. Require positive lower endpoints, so the exact quotient of closed intervals is \([(p-d_p/2)/(e+d_e/2),(p+d_p/2)/(e-d_e/2)]\). Compare the quotient and ratio intervals using exact rational endpoints and inclusive inequalities; touching is overlap. An overlap witness is the max lower endpoint; for disjoint intervals the positive separation is max lower minus min upper. These are exact statements about numeric rounding bounds only (not the probability that a physical value is in the interval). The checker does not assume statistically independent measurements, model uncertainties or propagate covariance: CODATA values are from a correlated adjustment. Display overlap establishes only stated numerical consistency under the chosen rounding model. Disjoint means that exact displayed-rounding consistency predicate is false, not that CODATA or a measurement is invalid.

`AXIOM-DISPLAYED-ROUNDING-QUOTIENT/0.1` claim object keys: `format`, literal `claim_id`, independently pinned `source_values_sha256`, `mode`, `synthetic_ratio`, `expected_relation`. The latter is `OVERLAP` or `DISJOINT`. Mode `PUBLISHED_DISPLAY` requires null synthetic ratio; `SYNTHETIC_RATIO_CONTROL` requires a different exact decimal ratio with the same derived quantum, clearly distinguished from published data. The claim itself and numeric row artifact each have caller-provided independent SHA-256 pins. Received reference digests alone do not authenticate the source. A valid comparison accepts or rejects the stated relation; malformed or mismatched input yields no report. A newly repinned and internally consistent source means changed declared data, not verified historical source. No inference from mere metadata or source URL. Each byte input/report ≤64 KiB, deterministic exact calculation, no external process or network. No new HTTP route or packaged entry point; module CLI is explicit.

## Actual reproducible checks

The [independent preimplementation oracle](../examples/rounding-quotient/frozen-oracle.json) SHA `efda1fd4c57d48030b3f056521787e4fb6da57250c75dddcd3ef2a978a0e44b9` uses Decimal coefficient/exponent parsing, integer common units and cross-product comparisons, not the checker. It freezes the actual case, synthetic shifted ratio, touching boundary and changed lexical precision controls. The Library's independent frozen expectations SHA `1c61237f4af014dc34a8d1fabdf92340dcee9f6630e90aacac481d85a6fa5625` and actual arithmetic report SHA `20c6d27b1492a29ecb4944c04d0a733d192851b85548e597094874421ccfdfd8` preserve the same actual intervals.

The published quotient lies in [`334524385189000/182187674279`, `111508128397000/60729224759`] and the reported ratio rounding interval is [`3672305346851/2000000000`, `3672305346853/2000000000`]. Actual overlap witness `3672305346851/2000000000`. Synthetic shift to `1836.152674426` is disjoint with positive exact gap `120050281401909/121458449518000000000`. Touching synthetic control `4.7 / 1.0` vs `1e1` intersects exactly at 5; changing denominator display to `1.00` makes those intervals disjoint (gap `45/199`). These controls are not publisher values.

```sh
python -m axiom.rounding_quotient \
  examples/rounding-quotient/published-overlap-claim.json \
  examples/rounding-quotient/codata-source-values.json \
  --claim-sha256 12ac7467274509b659fc1af8e8f9430debabd82d93c74eb0aa49e5ec21dd7710 \
  --source-values-sha256 8bb36d6700acd5150bd36750b10b2a6a698b8e2af27993c5fb57471fabeeca1a \
  --expect-status ACCEPTED \
  --compare-report examples/rounding-quotient/published-overlap-report.json \
  --report-sha256 2f709c697e840bf34ffd91bf4a2df92afe6711a43e7e34b373bfe7ea88523e91
```

The actual archived three outcomes in `examples/rounding-quotient`:

| Claim | Actual relation | Claim status | Raw claim SHA | Raw report SHA |
|---|---|---|---|---|
| published-overlap | OVERLAP | ACCEPTED | `12ac7467274509b659fc1af8e8f9430debabd82d93c74eb0aa49e5ec21dd7710` | `2f709c697e840bf34ffd91bf4a2df92afe6711a43e7e34b373bfe7ea88523e91` |
| synthetic-false-overlap | DISJOINT | REJECTED | `12fe402b634615562b21754e15eb1164578a3feffa6f4562fe68036cd9a9b9e0` | `dbebfd10024a0e298c4d2be2c04db13751a83920cba0e10b78ef2f56ced85c92` |
| synthetic-disjoint | DISJOINT | ACCEPTED | `389676f9cc60204da6134b4d2c616448aa69a078fdada90bb53022e24e4196d3` | `33fd25af68ae59f77265336d748cb0cef1ba862b2aa1372607c9a6468356b1e8` |

CLI exit zero means the independently expected status and optional exact saved report matched; both a legitimate acceptance or refutation can exit zero. Invalid or mismatched inputs exit 2 without a report. Actual in-process module CLI parity is tested alongside 120 independent integer cross-product controls and malformed/repinned unit, lexical, precision, resource and metadata-scope cases. The pure `verify` method reads no files; the CLI only reads explicit local caller paths. Do not equate this evidence with source authentication, scientific truth, independent measurement, uncertainty distribution, statistical significance, canonical admission or automated action.
