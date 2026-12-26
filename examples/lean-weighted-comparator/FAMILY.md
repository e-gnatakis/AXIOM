# Finite incidence-family bridge

A finite universe is a list of weighted point occurrences, with
nonnegative weights in a compatible ordered commutative additive
monoid. The family is a list of Boolean membership predicates.
Each occurrence is counted separately; with distinct point keys
this is the usual weighted finite universe. Each predicate position
is a separate family member even if two predicates have the same
extension. All rows have the same length, namely the family length.

Column-side mass is defined independently from the row aggregation:
a predicate sums exactly the weights of selected points, the union
selects a point if any predicate does, and pairwise intersections
are enumerated by pairing each head predicate with the remaining
tail and then recursively enumerating the tail pairs. The pair-slot
count has recurrence T(0)=0, T(n+1)=n+T(n). No self-pair is
generated. Pair positions are counted, not deduplicated predicate
values.

The proposed named theorems establish rectangular row length, the
pair-slot count, union membership semantics, and the number of
selected pair intersections at a point. Three exact correspondences
identify the row hit, coverage, and pair totals with the independently
defined individual, union, and intersection masses. The final column
bound derives weighted finite-family Bonferroni from those exact
correspondences and the existing generic row theorem.

The positive comparator checks all eight named statements. The
negative control uses an explicitly unpermitted axiom for the same
column bound. All earlier Nat, Rat and generic comparator cases remain.
The list representation does not claim a separately verified
bijection between numeric pair-index encodings; the recursive
head-tail enumeration defines the pair positions directly.

No additional Lean dependency or other concrete weight model is added.
