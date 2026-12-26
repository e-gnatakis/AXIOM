# Ordered additive weight extension

The generic incidence bound uses a compatible ordered commutative
additive monoid. The law bundle states a reflexive and transitive order,
the additive identity, associativity and commutativity, and monotonicity
under addition. Antisymmetry and totality are not required. The weight
type is arbitrary; each row carries a proof that its weight is
nonnegative.

Repeated addition replaces multiplication by the natural-number row
counts. The proof uses the verified natural incidence row bound, the
monotonicity and distributivity of repeated addition, and a finite-list
induction. A single generic total function handles all three incidence
counts.

The concrete rational specialization constructs the law bundle using the
bundled exact rational arithmetic lemmas. It proves that repeated
addition is rational multiplication by the natural-number cast, then
proves correspondence with each of the existing rational totals. The
resulting rational inequality is derived from the generic proof, not
from the earlier rational weighted-bound theorem.

The positive comparator checks the generic theorem, the rational
repeated-addition identity and the rational specialization. The negative
control uses an unpermitted axiom for the same generic statement. All
earlier natural and rational comparator cases remain. No real-number
model is instantiated here; applying the generic theorem to another
weight type requires establishing the stated laws for that type.

No additional Lean package dependency is introduced.
