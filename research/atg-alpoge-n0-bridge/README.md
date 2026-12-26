# Conditional ATG / Alpöge lattice comparison

This independent finite replay starts from Michael O. Rubinstein's [outline v1.5.15](https://github.com/mrubinst/alpoge-claude-rh-explained/blob/012038c8a91a873fe0e3b610a8113ab2eba1e9e6/rh-outline.tex#L1636-L1673), Appendix A.6, equation (A.27), dated 11 December 2026. The author's own illustration uses a Hermitian lattice over Q(sqrt(-23)). It is not the full formal proof or its theta-lift calculation. The mathematical input and bibliographic facts are in [source metadata](source-metadata.json); no third-party source text is archived. The [Alpöge announcement](https://alpo.ge/remark.pdf) and [independent MIT machine-check receipts](https://math.mit.edu/~drew/shortgrh/) concern the released RH/Dirichlet-GRH proof; **this replay does not perform those checks**.

The [ATG Dec 11 preprint](https://github.com/openai/math/blob/2c4c41bc28c6b9ea621a8ca587988cfff55c269c/preprints/Arithmetic-tensor-geometry-December-11-2026/build/main.tex#L125-L193) defines the spatial shared-index model with fixed sites in the Euclidean plane (Introduction, subsection Copying an index in the plane, lines 125–193, definitions 168–190; observed source Git blob `0a77d073455e0aad605714aed0fc009598b633a6`). The commit/blob and exact locator are frozen in source metadata; they are source identifiers, not a local whole-source-byte verification. The result here only addresses exact spatial distances of one finite set. It makes no claim about arbitrary extensions of ATG, arithmetic complexity, or physical dimensionality.

## Exact norm and finite shell

Write w=(1+sqrt(-23))/2, w²=w−6, N(a+bw)=a²+ab+6b², A=1+w. For x,y in Z[w], set q(x,y)=3N(x)+3N(y)+Tr(conj(x)Ay). The Hermitian matrix is H=[[3,A],[conj(A),3]], with determinant 1 because N(A)=8. The elementary completed-square identities are

    3q(x,y) = N(3x+Ay)+N(y) = N(3y+conj(A)x)+N(x).

They also give positivity away from zero. If q≤3 then N(x),N(y)≤9. Since 4N(a+bw)=(2a+b)²+23b², it follows that |b|≤1 and |a|≤3 for both coordinates. Exactly 15 elements satisfy N≤9; all 225 pairs are evaluated without floating-point arithmetic. There are exactly 12 nonzero vectors of q≤3, all of q=3. Thus the minimum is 3. An initial unarchived conjecture min=2 was false: Re(A)=3/2, so q(1,−1)=3, not 2. That failed estimate is retained in the metadata and report.

Taking one vector per antipodal pair gives six representatives. The replay evaluates the operator z↦Σv h(v,z) on the four rational basis vectors and obtains 9I. All 15 pairwise complex determinants between the six representatives are nonzero: the six complex directions are distinct. Hence no choice of orthonormal complex two-coordinate basis can turn all six linear forms into coordinate-axis forms. These are exact checks of the finite illustrative frame, **not** of the analytic theta-lift proof or complete classification of lattices.

## A planar obstruction

Take five points 0, e1, w e1, e2, w e2. All ten squared distances are calculated from q. Their twice-real Gram matrix after anchoring the origin is recovered by polarization:

    (2G)[i,j] = d(0,i)² + d(0,j)² − d(i,j)²
              = [[6,3,3,-10],[3,36,13,18],[3,13,6,3],[-10,18,3,36]].

The existing native matrix-rank synthesis and separate verifier establish rank 4 (nonzero minor 529, checked exact factorization). Since a planar Gram matrix has rank at most 2, no placement in R² preserves all ten distances. This obstructs a literal identification with the existing fixed planar ATG site geometry. It does not obstruct a projected or distance-changing model, a distinct higher-dimensional definition, or representing just selected distances. The 3-point restriction {0,e1,w e1} has rank 2 and is compatible with planar embedding. A standard orthogonal sum with Hermitian rank 2 has real rank 4 too; thus the dimensional obstruction is not peculiar to the non-split lattice. The six-direction property is a separate, stronger feature of this concrete illustration.

| Native rank assertion | Actual result |
| --- | --- |
| N0 twice-real Gram rank 4 | ACCEPTED |
| N0 false exact rank 2 | REJECTED, verified rank 4 |
| N0 planar restriction rank 2 | ACCEPTED |
| Standard orthogonal-sum real Gram rank 4 | ACCEPTED |
| Corrupted factor with fresh bytes, each case | INCONCLUSIVE / INVALID_EVIDENCE |
| Missing evidence, each case | INCONCLUSIVE / NO_EVIDENCE |

Native checks certify **only matrix rank** of the explicit rational matrices. Derivation of those matrices, the completed-square argument, finite shell and frame checks, and planar dimension reasoning are separate exact mathematics. There is no new mathematical novelty claim, source authentication, scientific truth verdict, or canonical promotion.

## Replay

Frozen metadata SHA-256 `d4eba295237093cb6f0906f641e81fa35f29082a9529d2b15be447c56743f34c`. Expected report SHA-256 `4950e201dd7ba93a5f64ce119da602c6af7d998ee5d6536d909a1318c8670983`. Actual read-only in-memory replay and three in-memory tests used native AXIOM source commit `42c5bb3ed5c2951b4b512cdc5416faf65612e0da`, tree `88093875ee9b232dd5ac7ff34dee054b648edf0d`. The source-pin-only correction was rerun on draft head `d5673abd6c99c83a072402d29643a38cf055fed0` after confirming the native source tree is unchanged from the base; the replay report differs only in the metadata SHA-256 field, and all three in-memory tests still pass. File-based standalone replay is independently required before merge.

```sh
PYTHONPATH=src python -B research/atg-alpoge-n0-bridge/replay.py \
  --source-metadata research/atg-alpoge-n0-bridge/source-metadata.json \
  | cmp - research/atg-alpoge-n0-bridge/report.json
PYTHONPATH=src python -B -m unittest discover -s tests -p test_atg_alpoge_n0_bridge.py -v
```

The newly authored files are outside the existing [limited license grant](../../LICENSE-SCOPE.md). No additional license grant is made.
