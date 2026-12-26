# Finite incidence-family packing bound

The full universe mass is the mass of the always-true predicate.
The new predicates and weights use the same finite occurrence and
indexed-family representation as the family bridge.

Assume every family member has mass at least a common lower bound,
and every head-tail pair intersection has mass at most a common
upper bound. Any selected mass is at most the full universe capacity,
by the nonnegativity of the weights. Induction on the family sums
the individual lower bounds and the pair upper bounds using repeated
addition. Combining these bounds with the verified column-side
Bonferroni inequality and the exact pair-slot length yields

    repeatAdd lower family.length
      ≤ universeCapacity points + repeatAdd upper (pairSlots family.length).

The order need only be the compatible preorder of the generic theorem.
Neither threshold requires an extra nonnegativity hypothesis for these
finite comparisons. If the displayed inequality is negated while the
two hypotheses hold, the theorem gives a contradiction. This is a
finite packing obstruction, not a claim about a limiting sequence or
a new concrete numeric weight model.

The positive comparator checks all five named statements. The negative
control proves the identical finite packing bound using a declared
unpermitted axiom. Earlier comparator cases remain unchanged and no
additional Lean package is used.
