# Michelson historical measurements: cross-source exact arithmetic

## What was checked

The [NIST Michelso certified values](https://itl.nist.gov/div898/strd/univ/certvalues/michelso.html)
report a mean of `299.852400000000`, sample standard deviation of
`0.0790105478190518`, and sample lag-1 autocorrelation of
`0.535199668621283` for 100 historical measurements of the speed of light in
air. The [NIST dataset metadata](https://itl.nist.gov/div898/strd/univ/michelso.html)
credits Dorsey (1944), Table 22, for the historical Michelson 1879 data;
its [certification methodology](https://itl.nist.gov/div898/strd/univ/certmethdef/michelso.html)
defines the statistics and the precision. The direct NIST ASCII-file
request returned HTTP 403 in the observed environment. NIST raw replay is
**NOT_RUN**; its raw byte identity with the R source is unestablished.

We independently obtained the [official R Project tabular source at revision
90766](https://svn.r-project.org/R/trunk/src/library/datasets/data/morley.tab?p=90766),
2122 bytes, SHA-256
`6247b3d5551d71e2fb882d36a8803c497397a3c0e2ca05448d2b667f537b80b2`.
The [R dataset documentation](https://stat.ethz.ch/R-manual/R-patched/RHOME/library/datasets/html/morley.html)
cites Michelson (1882), distinguishes this experiment from the later
Michelson–Morley experiment, and describes its integer coding. These are
two separately documented data/provenance lineages, not interchangeable
raw artifacts. For rights, [R's license page](https://www.r-project.org/Licenses/)
declares GPL-2 or GPL-3 for R as a package; the [NIST data rights policy](https://www.nist.gov/open/license)
distinguishes Standard Reference Data from other data and third-party rights.
No source table, row values, upstream software, or paper text is redistributed
here. Only our own code, numerical aggregate facts, scoped assertions and
reports are archived. No special data-specific redistribution permission is
asserted.

## Replay

From an installed AXIOM checkout, independently obtain the R table and compare
its exact digest. This script never requests a network resource:

```sh
python -B research/michelson-r-replay/replay.py --source /path/to/independently-obtained/morley.tab \
  | cmp - research/michelson-r-replay/report.json
AXIOM_MICHELSON_R_SOURCE=/path/to/independently-obtained/morley.tab \
  python -B -m unittest discover -s tests -p test_michelson_r_replay.py -v
```

Actual R-source replay on 26 December 2026 (using the unchanged native
rational checker from AXIOM merged commit
`fe466f2fcfc254cbe952bc64b8ab13d1afc35679`) produced
[report.json](report.json), SHA-256
`7daaea0daa21098b07cbd9933af62a8c4c0fd534c234fe5b3479ca79b81d9d7c`.
The report has deterministic sorted JSON serialization; each embedded native
assertion and report digest refers to those exact sorted JSON bytes with
indentation and a terminal newline, not an external CLI output format.

The parser checks 100 explicit row identities, experiment and run positions
(five groups of twenty in order), all integer speed fields, exact source file
layout, size and digest. The physical unit is millions of meters per second,
`(299000 + Speed)/1000`. It calculates the mean, sample variance and lag-1
autocorrelation from centered rational observations. An independently
expanded integer formula for the centered sums, including the two endpoints
for the lag numerator, must agree.

| Statistic | Exact result | Published decimal comparison |
|---|---:|---|
| Mean | 749631/2500 | 299.852400000000 exactly |
| Sample variance | 2341/375000 | Its square root rounds strictly to 0.0790105478190518 |
| Lag-1 autocorrelation | 2067289/3862650 | Rounds strictly to 0.535199668621283 |

The sample variance uses denominator 99; lag-1 uses the centered full
sum of squares in its denominator and 99 adjacent products in its numerator.
The lag test is sensitive to reordering the observations. No estimate of
experimental uncertainty, correction to vacuum light speed or modern
physical constant equality is made.

Existing native finite rational grid verification was executed on five singleton
aggregate assertions: mean (ACCEPTED), sample variance (ACCEPTED), lower and
upper strict decimal midpoint bounds for lag-1 (both ACCEPTED), and the
lower bound of the next larger display 0.535199668621284 (REJECTED with exact
counterexample). Each decimal midpoint is represented as two exact
eight-place limbs, with no change to the native profile's literal bounds.
The standard deviation midpoint check is separate exact arithmetic comparing
the squared interval endpoints against the exact variance; its square root is
not numerically approximated or claimed as a native square-root proof.

The native checks operate on independently extracted aggregate values, not
on the entire original row sequence natively. The embedded native cases
can also be replayed offline by ordinary CI without requiring the raw R
table. The optional external-source test reruns the whole scoped replay
with the actual pinned table. Neither path establishes identical NIST raw
bytes, measurement replication, validity of the historical paper, provenance
authentication, or canonical scientific admission.
