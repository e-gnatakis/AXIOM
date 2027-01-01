# Replay one CO₂ comparison in three local projects

Can a difference of **53.878 ppm** be recovered from a frozen table of NOAA
annual means? What happens if the proposed value changes to **53.879 ppm**?

This example uses existing AXIOM checks, the Library's published-data calculation,
and KOINON's local tools. Run it from a trusted checkout. It writes no registry
records and requires no API key or network during execution.

## Setup

Use the AXIOM checkout containing this example, with these two sibling checkouts.
Reference revisions for the original sources are listed below. Keep the original
file bytes, including line endings. The runner executes Library code and imports
local Python modules. Use reviewed code only. Hash checks do not sandbox code.

| Local directory | Source revision |
|---|---|
| AXIOM (base before adding this example) | [8fdfcf9](https://github.com/e-gnatakis/AXIOM/tree/8fdfcf9d5a1edfe2fd7eb614d986e5ca46bf611f) |
| LibraryOfAlexandriAI | [defa1fd](https://github.com/e-gnatakis/LibraryOfAlexandriAI/tree/defa1fd61e09248b7675fa214a4fd787940f066b) |
| KOINON | [b2ab26e](https://github.com/e-gnatakis/KOINON/tree/b2ab26e0968f579a97972809287d605fe55fabc6) |

From the AXIOM root on Linux, use CPython 3.12 with jsonschema 4.26.0 available
in an isolated environment. The example uses the KOINON source directly.
To prepare a fresh environment if needed, run the following first. This setup
step can require network access.

```sh
python3.12 -m venv .venv-replay
. .venv-replay/bin/activate
python -m pip install jsonschema==4.26.0
```

## Run

```sh
export PYTHONPATH="$PWD/src:$PWD/../KOINON/src"
python -B examples/noaa-replay/replay.py ../LibraryOfAlexandriAI
python -B examples/noaa-replay/controls.py ../LibraryOfAlexandriAI
```

A successful replay prints JSON and exits with code 0. Check both verdicts.
The controls run one positive case and four input-change tests on temporary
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

## Data credit

Xin Lan, Pieter Tans and Kirk W. Thoning, *Trends in globally-averaged CO₂
determined from NOAA Global Monitoring Laboratory measurements*, version
2026-12, [DOI 10.15138/9N0H-ZH07](https://doi.org/10.15138/9N0H-ZH07).
See the [Library snapshot, citation and limits](https://github.com/e-gnatakis/LibraryOfAlexandriAI/tree/defa1fd61e09248b7675fa214a4fd787940f066b/data/noaa-co2).
