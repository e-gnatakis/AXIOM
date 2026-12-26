# Weighted incidence comparator fixture

A generic example for AXIOM's Lean adapter. A Boolean incidence row records
membership of an element in an indexed finite family. `hits` counts true
positions, `covered` is the union indicator, and `pairs` counts unordered
pairs of distinct true positions (each pair counted once). A weighted row
attaches an arbitrary natural-number weight. The sum of weighted hits is
at most the sum of weighted covered indicators and weighted pair counts,
the two-term Bonferroni inequality written without subtraction.

The fixture uses only the pinned Lean toolchain and its bundled libraries.
Rows can be of any finite length; equal-length rows model an ordinary
incidence matrix. Weighting is over natural numbers, not arbitrary real
weights. No mathematical claim outside the named Lean statements is
in scope.

`Challenge.lean` supplies the trusted statements. `Common.lean` supplies
the shared definitions. The positive solution is intended to prove both
statements without assuming either one. The negative control uses an
explicit unpermitted axiom to prove the same weighted statement.

Expected comparator dispositions (to be established by the CI run):
positive `ACCEPTED` with exit 0; negative `REJECTED` with exit 1 and
successful statement comparison but failed axiom check. Missing or
inconclusive execution is not acceptance.

This is a comparator fixture, not a scientific claim or license grant.
