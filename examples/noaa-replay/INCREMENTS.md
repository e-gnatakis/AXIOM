# Did every corresponding annual CO₂ increment get larger?

**No.** Between 1987 and 1988, the published global marine-surface annual
mean rose by 2.48 ppm. Between 2017 and 2018 it rose by 2.39 ppm. A higher
decade mean alone cannot establish that all paired increments grew.

This exploratory question is ours. It tests a possible overinterpretation
of the [original decade contrast](README.md). NOAA did not make the
universal claim here. These are first differences of rounded annual means.
They are distinct from NOAA's growth-rate product.

## Full comparison

For each end year y from 1981 through 1989, subtract the earlier change
from the change 30 years later. All nine pairs use the same rule. Table
entries are in ppm. The last column is the largest possible twice-standard
uncertainty for that row under the conditional model below.

| End years | Early change | Late change | Difference D | Largest 2u |
|---|---:|---:|---:|---:|
| 1981 / 2011 | 1.20 | 1.87 | +0.67 | 0.54 |
| 1982 / 2012 | 0.74 | 2.03 | +1.29 | 0.48 |
| 1983 / 2013 | 1.68 | 2.75 | +1.07 | 0.44 |
| 1984 / 2014 | 1.54 | 1.94 | +0.40 | 0.50 |
| 1985 / 2015 | 1.47 | 2.31 | +0.84 | 0.50 |
| 1986 / 2016 | 1.43 | 3.42 | +1.99 | 0.52 |
| 1987 / 2017 | 1.71 | 2.15 | +0.44 | 0.62 |
| 1988 / 2018 | 2.48 | 2.39 | **−0.09** | 0.62 |
| 1989 / 2019 | 1.63 | 2.47 | +0.84 | 0.56 |

Under nearest-hundredth rounding, the four printing errors contribute
at most 0.020 ppm in total. The negative difference stays within
[−0.11, −0.07] under rounding alone. Measurement uncertainty is a
separate question. The negative sign does not establish a physical slowdown.

### Cross-check using all 240 monthly means

A separate calculation gives every month equal weight within each year.
All nine signs agree. For 1988 versus 2018, the contrast is −101/1200 ppm
(about −0.08417 ppm). The two series share measurements. Agreement under
this change in aggregation gives no independent replication. The controls
check the monthly file digest, all month keys, the exact negative contrast
and all nine signs. The uncertainty screen below uses the annual file only.

## A propagation error that nearly triples the calculated uncertainty

What if we average the nine differences? Their mean is 149/180 ppm per
one-year step. The sum telescopes to (410.08 − 388.75) − (352.79 − 338.91)
= 7.45 ppm. Only four endpoint years remain. This average is sensitive
to those endpoints and is distinct from a trend fitted through all years.

Even if annual errors are uncorrelated, adjacent changes share the
middle year with opposite signs. With three annual error variances a, b,
c, the two changes have covariance −b. Their summed variance is
(a + b) + (b + c) − 2b = a + c. AXIOM checks this symbolic identity
and rejects the version omitting covariance with the witness a = c = 0,
b = 1. In that case the wrong expression gives 2 and the correct one 0.

Applying the printed uncertainty proxies under that same annual model gives

| Propagation for the mean | Variance in ppm² | Standard uncertainty in ppm |
|---|---:|---:|
| Combine coefficients by year first | 185 / 900² | 0.01511 |
| Incorrectly assume nine independent contrasts | 1653 / 900² | 0.04517 |

The second calculation inflates standard uncertainty by √(1653/185) ≈ 2.99.
The code checks the endpoint calculation against the explicit covariance
correction across all sixteen interior years. This is a deliberately
constructed analysis error, with no claim that NOAA made it. The numbers
are conditional on uncorrelated annual errors. The next section relaxes
that assumption for the individual rows.

## What changes with covariance?

Use the annual file's printed Monte Carlo uncertainty column as a proxy
for marginal standard uncertainties uᵢ. Hold those values fixed. We do
not have the joint error distribution. As a sensitivity screen, ask whether
D is positive and at least twice its propagated standard uncertainty.

- With zero covariance between years, **eight** pairs clear this threshold.
- With all positive semidefinite covariance matrices having the same
  diagonal allowed, **six** clear it for every such matrix. The two
  sensitive comparisons end in 1984/2014 and 1987/2017.

The rule is descriptive. It has no assigned coverage probability. Adjacent
rows share years. These counts are neither independent trials nor evidence
for a fitted long-term acceleration. The extreme correlations serve as
mathematical stress tests. No estimate of actual NOAA correlations is made.

### Derivation and boundaries of the check

Order the observations as early start, early end, late start, late end.
With signs s = (+1, −1, −1, +1), D = sᵀx. For covariance C, linear
propagation gives V = sᵀCs. See [NIST, law of propagation of uncertainty](https://pml.nist.gov/cuu/Uncertainty/combination.html).
Cauchy–Schwarz bounds each |Cᵢⱼ| by uᵢuⱼ, so V ≤ (Σuᵢ)².
Equality is attainable for each contrast by taking C = vvᵀ with vᵢ = sᵢuᵢ.
Each bound applies to one row. No single joint fitted model is assumed.

KOINON checks the signed subtraction. AXIOM checks nonnegativity of
D² − 4[(1−t)Σuᵢ² + t(Σuᵢ)²] on the full closed interval 0 ≤ t ≤ 1.
The covariance mixture connects the diagonal model to an attainable
maximum. The upper-bound argument above supplies the extension to other
covariances. AXIOM verifies the polynomial step only. A separate sign
check prevents a large negative D from passing when squared. Computation
uses integer hundredths of ppm and exact rational counterexamples.

## Reproduce

Use the trusted sibling checkouts and source setup in [README](README.md).
From the AXIOM root run

```sh
export PYTHONPATH="$PWD/src:$PWD/../KOINON/src"
python -B examples/noaa-replay/increments.py ../LibraryOfAlexandriAI > observed.json
cmp observed.json examples/noaa-replay/increments.json
python -B examples/noaa-replay/controls.py ../LibraryOfAlexandriAI
```

[Machine-readable results and witnesses](increments.json) ·
[Implementation](increments.py) · [Frozen CSV and source credit](https://github.com/e-gnatakis/LibraryOfAlexandriAI/tree/4dfcc512da408ae8d58a2190365e7709ee22fd1c/data/noaa-co2)

Data credit belongs to Xin Lan, Pieter Tans and Kirk W. Thoning, NOAA GML,
version 2026-12, [DOI 10.15138/9N0H-ZH07](https://doi.org/10.15138/9N0H-ZH07).
