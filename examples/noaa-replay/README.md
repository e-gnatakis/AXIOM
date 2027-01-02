# Replay one CO₂ comparison in three local projects

Can a difference of **53.878 ppm** be recovered from a frozen table of NOAA
annual means? What happens if the proposed value changes to **53.879 ppm**?

This example uses existing AXIOM checks, the Library's published-data calculation,
and KOINON's local tools. Run it from a trusted checkout. It writes no registry
records and requires no API key or network during execution.

**New research question.** Was every corresponding one-year increment
larger in the later decade? [See all nine contrasts, the counterexample
and the covariance sensitivity analysis](INCREMENTS.md).

## Setup

Use the AXIOM checkout containing this example, with these two sibling checkouts.
Reference revisions for this replay are listed below. Keep the original
file bytes, including line endings. The runner executes Library code and imports
local Python modules. Use reviewed code only. Hash checks do not sandbox code.

| Local directory | Source revision |
|---|---|
| AXIOM (base before adding this example) | [8fdfcf9](https://github.com/e-gnatakis/AXIOM/tree/8fdfcf9d5a1edfe2fd7eb614d986e5ca46bf611f) |
| LibraryOfAlexandriAI | [4dfcc51](https://github.com/e-gnatakis/LibraryOfAlexandriAI/tree/4dfcc512da408ae8d58a2190365e7709ee22fd1c) |
| KOINON | [e570be3](https://github.com/e-gnatakis/KOINON/tree/e570be3784cd831a1dc625dea8e6f44040753d8b) |

From the AXIOM root on Linux, use CPython 3.12 with jsonschema 4.26.0 available
in an isolated environment. The source route uses KOINON directly. For wheels, skip to
[Installed packages and graph check](#installed-packages-and-graph-check).
To prepare a fresh environment if needed, run the following first. This setup
step can require network access.

```sh
python3.12 -m venv .venv-replay
. .venv-replay/bin/activate
python -m pip install jsonschema==4.26.0
```

## Run from source

```sh
export PYTHONPATH="$PWD/src:$PWD/../KOINON/src"
python -B examples/noaa-replay/replay.py ../LibraryOfAlexandriAI
python -B examples/noaa-replay/controls.py ../LibraryOfAlexandriAI
```

A successful replay prints JSON and exits with code 0. Check both verdicts.
The controls include one positive case and four input-change tests on temporary
copies, including a one-hundredth change to a published annual mean and removal
of 12 monthly observations. A changed input causes replay to stop. If that
happens, compare the input against the cited revision before updating any pins.

| Calculation | Expected output |
|---|---|
| 1980–1989 mean, equal weights per year | 345.161 ppm |
| 2010–2019 mean, equal weights per year | 399.039 ppm |
| Later minus earlier, checked by KOINON | 26939/500 ppm |
| AXIOM equality, 53878 thousandths of a ppm | ACCEPTED |
| AXIOM equality, 53879 thousandths of a ppm | REJECTED |
| Library comparison with equal weights per month | 53.87775 ppm |

The Library recomputes 20 annual and 240 monthly observations across the
two periods. Its full output must match the archived result byte for byte.
KOINON checks the annual CSV digest and subtracts the two means as rational
numbers. AXIOM parses the annual source separately, regenerates each archived
assertion and checks its finite integer equality. Only the annual comparison
receives AXIOM verdicts.

The 0.001 ppm control tests exact arithmetic on the published values.
It says nothing about instrument resolution, uncertainty or attribution.
The two aggregations share underlying observations. No original sensor data
were independently reproduced.

The source route requires both sibling source imports. Use the same
PYTHONPATH as above to run the [paired differences](INCREMENTS.md).

Add `--environment` to either replay.py invocation to emit a separate local
runtime record on stderr. It includes local paths, so review before sharing.
The replay JSON stays byte-identical. CI logs wheel hashes separately.

## Installed packages and graph check

Use this route to test a clean installation. The default route above still
requires the AXIOM source checkout. Both routes use the same local claims
and assertions in this example's parent repository.

From the AXIOM root, use a fresh CPython 3.12 virtual environment and the
trusted sibling checkouts in the table. The first three commands below
prepare the environment and may need network access for build and runtime
dependencies. For offline installation, provide a compatible local wheelhouse
with pip's no-index and find-links options. Keep the environment separate
from the source trees. These commands do not publish packages.

```sh
python3.12 -m venv ../noaa-venv
P=../noaa-venv/bin/python
"$P" -m pip install . ../KOINON jsonschema==4.26.0
"$P" -m pip check
"$P" -I -B examples/noaa-replay/replay.py --installed ../LibraryOfAlexandriAI
"$P" -I -B examples/noaa-replay/installed_checks.py ../LibraryOfAlexandriAI
```

The first replay checks only the data and arithmetic. The last command also
exports and verifies the Library claim dossier. The strict Library command `scripts/noaa_evidence.py` checks both CSVs and result.json against the registry
without reading EXP-019/020. The historical generic exporter remains unchanged. Neither exporter recomputes the calculation.

The five installed checks cover the runtime record, explicit selection, isolated execution,
the exact output, and the graph binding. The registered claim depends on the
pinned dataset and the archived result supports the claim. The check matches
the graph's report digest to the recomputed result, verifies the dossier and
then requires refusal of a copy falsely authorizing promotion. The canonical
record list for this claim stays empty.

### Interpreting a failure

- Use the virtual environment's interpreter with `-I`. Editable installs and
  source-path overrides are outside the installed check.
- The check compares package location, version, and a digest over sorted
  relative paths and file hashes for Python, JSON, and SMT2 files. Different
  releases or changed fixtures require a fresh review. Imports happen before
  these checks. Use trusted code and a trusted environment.
- A different Library registry snapshot can change the dossier digest even
  when the underlying numbers agree. Check the cited revisions first.

### Local observation · 2 January 2027

Two builds of each project's package inputs at the original revisions (Library defa1fd, KOINON b2ab26e)
gave identical wheel bytes per project with a fixed build timestamp. The
source run and the installed runs, including a separate local build from
[KOINON v0.3.0 source](https://github.com/e-gnatakis/KOINON/tree/4894fd6ae9fed96d9dc1f9fefd480c0291ace44f),
all produced the same replay JSON. Its SHA-256 including the final newline is
`b36fdbd1260b8dc4252b1065693771e34aa6c92d46d9a75dd5d1d078537f7b4c`.

The test used Linux x86-64, CPython 3.12.16 and locally available dependencies
including jsonschema 4.26.0 and rpds-py 2026.6.3. The older AXIOM receiver
lock specifies rpds-py 2026.12.2, so the historical locked environment remains
a separate test. The locally built KOINON wheel differs in archive digest
from the published asset. This test makes no claim about the release binary,
dependency provenance, or independent scientific review.

## Data credit

Xin Lan, Pieter Tans and Kirk W. Thoning, *Trends in globally-averaged CO₂
determined from NOAA Global Monitoring Laboratory measurements*, version
2026-12, [DOI 10.15138/9N0H-ZH07](https://doi.org/10.15138/9N0H-ZH07).
See the [Library snapshot, citation and limits](https://github.com/e-gnatakis/LibraryOfAlexandriAI/tree/4dfcc512da408ae8d58a2190365e7709ee22fd1c/data/noaa-co2).
