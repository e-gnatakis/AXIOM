# Finite interval counting comparator fixture

For an arbitrary Boolean indicator on natural-number indices, the
selected indices are obtained by filtering the actual natural-number
list of a half-open interval [start, start + length). The count is
the length of that filtered list. The named membership and no-duplicate
statements establish its enumeration semantics.

Splitting an interval at a length m gives the exact concatenation of
the two selected lists and the corresponding count addition. Length
monotonicity then permits bounding the final partial block by the next
complete block. If every complete aligned block in the cover has count
at most a common bound, the interval count is at most that bound times
the exact block count: quotient plus one precisely for a nonzero
remainder. The quotient wrapper requires a positive block width. Its
hypothesis includes the full final block when there is a partial block;
it does not assume a bound only on the blocks strictly inside the
interval.

The dyadic blocks are [2^k, 2^(k+1)), starting at index 1. Their
recursive sum for k<K equals the count of [1, 2^K) exactly. If each
block count is at most A*(k+1), the doubled count is at most
A*K*(K+1), avoiding fractional division. A shorter initial prefix
satisfies the same bound.

The positive comparator checks all eleven named finite statements.
The negative control proves the identical dyadic count bound using
an explicitly unpermitted axiom. Every check uses the pinned
dependency-free Lean toolchain; no other theorem outside the finite
statements is asserted.
