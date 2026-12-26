# Rational-weight extension

The additional theorem uses Lean's exact built-in rational number type.
Each weight is a rational with a proof of nonnegativity. Distinct rows
may have different positive denominators; the weights are not rounded,
converted to naturals, or restricted to a shared denominator. Row counts
are natural numbers, embedded exactly into the rational numbers.

The theorem quantifies over arbitrary finite lists of these weighted
incidence rows. It reuses the original natural-number row bound, lifts
that inequality under the exact natural-number cast into the rationals,
and combines the weighted row inequalities by induction and order
monotonicity. The empty family and zero weights are included.

The signed-weight counterexample is a single row containing three true
positions, with weight -1. Its weighted hits are -3 while the sum of
weighted union and pair terms is -4. The expected universal inequality
does not extend to unrestricted signed weights.

The original natural-weight comparator cases remain unchanged.
The rational comparator cases are expected to accept the two proved
rational statements and reject the alternative proof of the rational
weighted bound using an unpermitted axiom. Every case must run in a clean
sandbox under the pinned toolchain. This extension has no new Lean
package dependencies and makes no claim about real-valued weights.
