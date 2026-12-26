# Conditional Stefan–Boltzmann prefix replay

This exercise checks a small, precisely identified consequence of the
**stated** Stefan–Boltzmann formula and exact SI constants. It is not a
derivation of blackbody radiation, an empirical test, an independent
authentication of a source publication, or a verification of the full
CODATA article. Nothing here authorizes canonical promotion.

## Source and premise boundary

The metadata-only [source mapping](source-metadata.json) identifies the
CODATA 2022 report by DOI [10.1063/5.0279860](https://doi.org/10.1063/5.0279860),
Table XXXII / printed page 033105-44 and the equivalent formula on printed
page 033105-53, the
[CGPM 2018 Resolution 1](https://doi.org/10.59161/CGPM2018RES1E), and
[DLMF section 4.24](https://dlmf.nist.gov/4.24). The team inspected the
official source text, not independently retained full source binary bytes;
the binary hash is explicitly unavailable rather than invented. Only
bibliographic identifiers, factual constants/formula and explicit
mathematical premises are recorded. No raw PDF, protected article text,
external data files or upstream implementation are included.

The pre-computation case and series term counts were fixed: strict interval
prefix, deliberately adjacent false interval, and the same prefix with only
the coarse `3 < pi < 4` premise; 12 terms plus the next for atan(1/5), four
plus the next for atan(1/239). A bounded rational enclosing pi interval was
then selected for the existing checker and is validated by exact comparison
to the analytic enclosure. The source metadata is separately pinned at
SHA-256 `e60de5e06435c58a71d1081cb77985754eeac908caf47b6722b5f0db1bfd2ee0`. This is a fixed reviewed transcription, not a generic
source adapter or proof of source authenticity. Any mismatch to the
independently reviewed pin (even a re-pinned altered source, constant,
invented binary digest or missing premise) is rejected before native work.

The conditional formula is sigma = 2*pi^5*k^4/(15*h^3*c^2), with
h=662607015/10^42 J s, k=1380649/10^29 J/K, c=299792458 m/s.
Use the alternating arctan series at 1/5 and 1/239, with even truncations
strict lower and the next odd truncation strict upper. The rational
tangent double-angle calculations are 5/12 and 120/119; subtracting
atan(1/239) gives tangent 1. The checked branch inequalities
0 < 4*atan(1/5)-atan(1/239) < 4/5 < pi/2 give Machin's identity under
the stated analytic premises. The resulting exact series enclosure
lies inside the rational interval
[657408909/209259755, 411557987/131002976].
The analytic identities and monotonicity remain **mathematical premises**;
native AXIOM does not verify transcendental identities or the translation
from publication text into this formula.

The exact scaling is S(x)=10^17*sigma=C*x^5, where
C=(2/15)*1380649^4*(10^9)^3*(1/662607015)^3*(1/299792458)^2.
This representation uses bounded literal factors in the existing
whole-interval polynomial profile; no backend or schema changes.
Exact endpoint arithmetic and epsilon=1/10^9 in scaled units independently
establish strict margins on both sides. The native certificate producer
and separate independent integer-pair verifier recheck five polynomial
claims, including intentionally false universal lower/upper claims.

| Case | Native polynomial outcome | Meaning for the physical prefix |
|---|---|---|
| Tight lower | ACCEPTED, independent certificate valid | Strict lower margin |
| Tight upper | ACCEPTED, independent certificate valid | Strict upper margin |
| Adjacent lower | REJECTED, independent certificate valid | Adjacent threshold universal assertion false; actual adjacent physical claim is rejected using the tight upper proof, not an arbitrary witness |
| Coarse lower | REJECTED, independent certificate valid | Fails as a universal assertion on [3,4], not a refutation at actual pi |
| Coarse upper | REJECTED, independent certificate valid | Same distinction |

The conditional outcomes are therefore ACCEPTED for
5670374419/10^17 < sigma < 5670374420/10^17 W m^-2 K^-4,
REJECTED for the strictly adjacent higher interval and INCONCLUSIVE for
the positive prefix with only the coarse pi premise. All five re-pinned
mutated native certificates are rejected by the independent verifier.
The native statuses are not silently relabelled; the physical mapping
decisions are distinct conditional report fields.

## Reproduce privately in an authorized environment

Install the current reviewed AXIOM implementation in an authorized
development environment; existing dependency and license release gates
remain separate. From the repository root:

```sh
D=research/stefan-boltzmann-prefix
python -B "$D/replay.py" --source-metadata "$D/source-metadata.json" \
  --source-metadata-sha256 e60de5e06435c58a71d1081cb77985754eeac908caf47b6722b5f0db1bfd2ee0
python -B -m unittest discover -s tests -p test_stefan_boltzmann_prefix.py -v
```

The exact [recorded report](report.json) is 5575 bytes, SHA-256
`cd19771b0b80c5f31d3ae88a9b705839ad13053861094aedf36ea789631bf2cd`. Replay deterministically reconstructs the canonical native
assertions, producer results, portable certificates and independent
verification results, and retains their individual hashes in the report.
No external source retrieval, network request, proof of general
publication semantics or use of private/raw third-party data occurs at
runtime.

These new paths are **not included** in the [limited license grant](../../LICENSE-SCOPE.md);
the source terms and the project-wide license/public distribution gates
remain separate. No additional license grant is made by this exercise.
