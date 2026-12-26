# Composite finite check of the classical Paley(17) Ramsey lower bound

This is a fixed, self-authored replay of a **known mathematical lower-bound
witness**, linked to a recent candidate paper. It is not a new discovery,
not proof of the upper bound, and not a reproduction of the paper's LRAT
checker or formal Lean developments. There are no new production AXIOM
profiles, external solver calls, AnTT runs, dependencies or CI workflow changes.

## Bibliographic source and precise claim

The official [arXiv:2607.00815v1](https://arxiv.org/abs/2607.00815v1),
Stefan Szeider, 1 July 2026, reports R(4,4)=18 as one case study for the
LRAT-Catcher Lean theorem import tool. The [v2 revision](https://arxiv.org/abs/2607.00815v2)
of 7 September 2026 is retitled *Streaming LRAT Certificates into Lean Theorems*;
its abstract is more general and does not explicitly state that number.
Treat the explicit v1 reported claim as version-specific. Both official license
links identify the [arXiv non-exclusive distribution license](https://arxiv.org/licenses/nonexclusive-distrib/1.0/license.html),
not general third-party redistribution rights. No paper text, upstream source
code, proof objects, or datasets were copied or executed.

This equality is classical, not a result discovered by the recent work:
R. E. Greenwood and A. M. Gleason, [*Combinatorial Relations and Chromatic Graphs*](https://doi.org/10.4153/CJM-1955-001-4),
Canadian Journal of Mathematics 7 (1955), 1–7, gives the value 18.
Here we establish only R(4,4)>17 (equivalently, R(4,4)≥18), by constructing
a complete two-colored graph on 17 vertices with **no monochromatic K4**.
We do not test all colorings on 18 vertices or the recent preprint's
implementation or reported formal theorem equality.

## Standalone explicit coloring and complete finite census

Use vertices 0 through 16 modulo 17. For every unordered distinct pair,
color it red exactly when the difference modulo 17 is a nonzero square;
otherwise color it blue. The generated nonzero square set is
{1,2,4,8,9,13,15,16}. It is closed under negation, so coloring is
undirected; all 136 edges are present and 68 are red.

The self-authored [replay.py](../research/paley17-replay/replay.py)
SHA-256 `847bf7f3bcfc6e312f286c350278a26221f6b1f00c901f0610d69dcc8dc92c85` generates the graph by modular integer arithmetic,
then explicitly enumerates all C(17,4)=2380 four-vertex subsets, evaluating
all six edges of each subset. Actual original counts by red-edge cardinality
0 through 6: **[0,204,510,952,510,204,0]**. There are zero all-red and
zero all-blue K4s. Thus this exact coloring is a finite counterexample to
the universal monochromatic-K4 property at n=17.

The explicit negative control changes exactly edge (2,9) from blue to red.
Reenumerating all 2380 sets finds three red K4s ({0,1,2,9}, {1,2,9,10},
{2,9,10,11}) and zero blue K4s. The altered histogram is
[0,189,495,940,537,216,3]. This is a deliberately invalid lower-bound
witness, not a published graph or claim.

The actual standalone [report.json](../research/paley17-replay/report.json)
SHA-256 `3de8b5d8343fc7325b02b25be7d00ca252ea8015a7ede2c3e725ba8920c7c5fe` preserves both complete censuses, source mapping
checks below, and scope flags. To reproduce it with Python 3.10+ standard
library only:

```sh
python research/paley17-replay/replay.py > local-paley17-report.json
cmp local-paley17-report.json research/paley17-replay/report.json
```

The exact report explicitly records native_axiom_profile_executed=false
because it is the standalone enumeration observation. The separate native
subproblem reports below do not rewrite that observation.

## Programmatically checked reduction and existing native proof

The finite problem also admits a compact independent decomposition:

1. Multiplication by nonsquare 3 is a permutation modulo 17 which swaps
   red and blue. Check all 136 edge colors under this mapping. Therefore
   any blue K4 would map to a red K4.
2. For every red edge {u,v}, the affine map
   w ↦ (w−u)(v−u)⁻¹ mod 17 sends u,v to 0,1, is bijective, and preserves
   every edge color. The actual replay checks 68 such maps and all their
   9248 edge-color preservation instances, not only one chosen edge.
3. A red K4 containing the normalized edge {0,1} must choose two
   distinct common red neighbors. The explicit checked common red
   neighbor set is {2,9,16}. Each of its three internal pairs is blue.

Use Boolean variables v2,v9,v16 for selecting common neighbors. At least
two selected among three is encoded by (v2∨v9), (v2∨v16), (v9∨v16).
Each blue pair is forbidden by the corresponding clause containing its
two negated variables. These six clauses are the **normalized local
subproblem only**. Native AXIOM receives this exact CNF and a five-step
explicit resolution proof to the empty clause, verified by the existing
[propositional resolution checker](PROPOSITIONAL_RESOLUTION_0.1.md).
The full lower bound is composite evidence: the finite constructive
enumeration and programmatically verified symmetry mapping above,
together with this separate native normalized proof. The native checker
does not itself establish the graph transformation or the global Ramsey
statement, and this is not LRAT replay.

In the single-edge flip control, the two vertices 2 and 9 are now
adjacent red, so remove exactly their nonedge clause. The otherwise
identical five-clause CNF is satisfiable with v2=true, v9=true, v16=false.
The existing checker verifies this total satisfying assignment and
**rejects the altered UNSAT claim**. The symmetry argument applies only
to the original Paley coloring: the altered graph needs no global
symmetry claim, and its actual four-vertex red witness is explicitly
checked by the standalone enumeration.

Frozen graph-to-CNF binding and independently constructed evidence before
native verification: [frozen-design.json](../examples/paley17-normalized/frozen-design.json)
SHA-256 `f766b229237644de358058781486ed7f470c93677fe49dcd0d24e36ab9f92413`. Actual native verification report hashes:

| Scoped CNF | actual native result | report SHA-256 |
|---|---|---|
| Original normalized case | ACCEPTED, 5 resolution steps, 24 literal operations | `a6882d0ad95a2b4505715368c4c2c4060a7297df4ddfb51deb403e535754f4fc` |
| Flipped normalized wrong UNSAT | REJECTED, satisfying all 5 clauses, 10 literal operations | `e3a2b14ae92e16c6fbc58060dd9964895fa915ff128a154bb06134587c09f7a8` |

These were actually executed through the existing pure resolution verifier
on its exact current source and schema bytes, not a solver prediction or
mocked result. The exact archived assertion, evidence, and report files
can also be replayed via the installed native module from a reviewed
checkout:

```sh
python -m axiom.resolution examples/paley17-normalized/paley17-normalized-red-additional-two-assertion.json \
  --input-sha256 430cf5e50a142a617cebfd328c1d878cc97eb5cbebc00ee766e690f0d37f843f \
  --schema-sha256 a36dd9db0bea8d8074af9e722557abdd7af14579e64a5a8482bf332d08f70c36 \
  --evidence examples/paley17-normalized/paley17-normalized-red-additional-two-evidence.json \
  --evidence-sha256 ad115cca55a758de74dc6c295bf9aa541d0f4439777480106cdfb76bfab8f097 \
  --evidence-schema-sha256 f471eaf9cb1149c14c9111dd47f0cc4d612b04a2ff6a824a58acfa5fe2515270 \
  --expect-status ACCEPTED \
  --compare-report examples/paley17-normalized/paley17-normalized-red-additional-two-report.json \
  --report-sha256 a6882d0ad95a2b4505715368c4c2c4060a7297df4ddfb51deb403e535754f4fc

python -m axiom.resolution examples/paley17-normalized/paley17-flipped-normalized-false-unsat-assertion.json \
  --input-sha256 867b67536818e203683d48e5591ffd9eeea9cadf92f0f37fefb48f1db89fa8b4 \
  --schema-sha256 a36dd9db0bea8d8074af9e722557abdd7af14579e64a5a8482bf332d08f70c36 \
  --evidence examples/paley17-normalized/paley17-flipped-normalized-false-unsat-evidence.json \
  --evidence-sha256 31a8b62152df4a5a31f1e1233b5f1971b8f93f4f10f47ff68b667b518ca810ff \
  --evidence-schema-sha256 f471eaf9cb1149c14c9111dd47f0cc4d612b04a2ff6a824a58acfa5fe2515270 \
  --expect-status REJECTED \
  --compare-report examples/paley17-normalized/paley17-flipped-normalized-false-unsat-report.json \
  --report-sha256 e3a2b14ae92e16c6fbc58060dd9964895fa915ff128a154bb06134587c09f7a8
```

The five focused regression tests use an independently implemented Euler
criterion for edge colors, exhaustive bitset subsets instead of the
production census generator, independent inverse search, checks of all
eight possible Boolean assignments against explicit graph-local meaning,
actual native report parity and repinned wrong resolution/non-satisfying
assignment nonproof controls. All five passed in the preliminary
read-only in-memory fixture execution; exact committed-file CI and
independent review remain separate evidence gates. Neither source
redistribution nor a new mathematical discovery, canonical knowledge
promotion, independent scientific peer review or producer authentication
is represented by this work.
