# Conditional ATG / unit-distance bridge (nine-point example)

The original [ATG preprint, Dec 11 edition](https://github.com/openai/math/blob/main/preprints/Arithmetic-tensor-geometry-December-11-2026/build/main.tex) and [unit-distance manuscript](https://cdn.openai.com/pdf/74c24085-19b0-4534-9c90-465b8e29ad73/unit-distance-proof.pdf) motivate this small scoped construction. These source facts are recorded in [frozen metadata](source-metadata.json), not copied paper bytes. The ATG TeX Git blob identifier was observed as `0a77d073455e0aad605714aed0fc009598b633a6`; this is not a raw PDF SHA-256 pin. Neither publication is reproduced or independently verified in full.

## Formal reduction and finite graph

Choose the nine points `(a+b*r/2,b*r/2)` with a,b in {0,1,2}, where r is either real root of r²=2. For a difference with integer parameters a,b,

```text
(2a+b*r)^2 + (b*r)^2 - 4(a^2+b^2+a*b*r) = 2*b^2*(r^2-2).
```

This is a formal identity over Q[a,b,r]. The existing native AXIOM identity producer and independent integer certificate verifier check it. Under the separate premise r²=2 it gives the squared-distance expression A+B*r with A=a²+b² and B=ab.

Both real roots of r²=2 are irrational: if r=p/q in lowest integer terms, p²=2q² implies p even, then q even, contradicting lowest terms. This elementary argument is not checked by the native identity profile. Consequently A+B*r=1 for integer A,B if and only if A=1 and B=0. Changing r to -r negates B, preserving the unit predicate. The 36 unordered pairs are checked directly by exact arithmetic in the quadratic ring, not floating-point comparisons.

In the ATG definitions, attach one independent two-valued shared index to each unit-distance edge, grouping factors at every vertex. Its edge wire contributes distance 1 times one bit. This gives the weight 12 for the explicitly constructed tensor, with local dimensions 2 raised to the vertex degrees. The maximum local dimension is 16. The claimed false edge count 13 and universally sufficient dimension cap 8 are contradicted by this construction. The finite replay enumerates actual sparse 0/1 support rows for three cuts. Distinct row supports are disjoint, proving the exact flattening ranks 4,16,4096 over Q (and C).

The classical field argument and graph-specific construction are separate from the native formal certificate: no general ATG lower bound, full unit-distance theorem, scientific theory or new physical law is established. The ATG theorem and its conditions can imply a lower bound for this fixed tensor; that theorem itself is a cited premise, not replayed here. Nor does an arbitrary tensor inherit the unit-distance graph's cost. The two conjugate embeddings need not preserve nonunit distances.

## Outcomes and controls

| Scope | Result |
| --- | --- |
| Native formal residual identity | ACCEPTED |
| Native identity with deliberately altered mixed coefficient | REJECTED, exact witness |
| Native identity incorrectly dropping the residual for unrestricted r | REJECTED, exact witness |
| Repinned corrupted coefficient map | All three refused by independent native verifier |
| Exact finite pair coefficients and graph | 36 pairs, identical 12 unit edges, dimensions as recorded |
| Exact selected sparse flattenings | 3 ranks: 4, 16, 4096 |
| Coarse r in [-2,2], omission of r²=2 and irrationality | INCONCLUSIVE for unit classification: original squared-distance range [1/2,5] contains both unit and nonunit values |

Formal negative witnesses are substitutions for unrestricted formal variables, not counterexamples satisfying r²=2. The relaxed interval is only an information-losing control. When the premise r²=2 is omitted, the unreduced squared distance at a=b=1 is (1+r/2)²+(r/2)² = 1+r+r²/2 = 1/2+(r+1)²/2. Its minimum is 1/2 at r=-1 and maximum is 5 at r=2; r=0 gives 1. The earlier unmerged draft mistakenly applied the quotient-reduced expression A+B*r after dropping r²=2, labeling [0,4] as the original norm range. The corrected metadata/report now use the unreduced norm. No claim that actual square roots attain all points in the relaxed range.

## Reproduce from an authorized checkout

The frozen metadata SHA-256 is `9ee5626546ab41cb9c4fe29adf45e743b7444b34311291d78fbeb0f4405fa6e9` (4275 bytes). The [archived report](report.json) SHA-256 is `f9432aa3a2d6944cae597230361cff9b54748199fbf09d6be02df76ad7436f26` (6730 bytes). An actual read-only in-memory replay from the clean AXIOM source checkpoint `aa6dd5fa90c30fc007edadfdd718fcf741e561ec`, using its exact native source, completed with all three decisive certificates and three rejected corruptions. Three in-memory tests passed using the exact frozen metadata/report bytes and actual native verifier; file-based checkout execution is separately required.

```sh
python -B research/atg-unit-distance-bridge/replay.py \
  --source-metadata research/atg-unit-distance-bridge/source-metadata.json \
  --source-metadata-sha256 9ee5626546ab41cb9c4fe29adf45e743b7444b34311291d78fbeb0f4405fa6e9 \
  | cmp - research/atg-unit-distance-bridge/report.json
python -B -m unittest discover -s tests -p test_atg_unit_distance_bridge.py -v
```

Use the reviewed existing base installation or the exact source on PYTHONPATH. This does not fetch external papers or require external models. Source identity, original PDF bytes, mathematical novelty, scientific authority and canonical promotion are not certified. New authored files are outside the [limited license grant](../../LICENSE-SCOPE.md). No additional license grant is made.
