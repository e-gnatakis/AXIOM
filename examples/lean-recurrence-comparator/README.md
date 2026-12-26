# Denominator-cleared integer recurrence transfer

A standalone, dependency-free comparator fixture for arbitrary integer-valued sequences indexed by natural numbers. The recurrence and initial condition are explicit universally quantified premises:

    u(0)=0
    d(k+2) u(k+2) = a(k+1) u(k+1) - c(k+1) u(k)  for every k >= 0.

Write Q(n)=prefix(d,n) and F(n)=numerator(a,c,d,n). The definitions use shifted indices n=h-1 so that:

    Q(0)=1, Q(n+1)=Q(n)d(n+2)
    F(0)=1, F(1)=a(1)
    F(n+2)=a(n+2)F(n+1)-c(n+2)d(n+2)F(n).

The numerator is defined through a recursive adjacent pair. The first named theorem confirms its second-order recurrence. The second named theorem proves

    Q(n) u(n+1) = u(1) F(n)  for every n >= 0,

using adjacent-pair induction. The algebraic step only uses distributivity and associative/commutative integer multiplication. There are no quotient operations, nonzero-denominator hypotheses, modular invertibility assumptions, or claims that the recurrence determines a unique sequence.

The trusted challenge contains the two target statements. The intended positive solution imports the common definitions, and the negative solution states an explicitly unpermitted axiom for the same transfer identity. Exact-head CI is required to establish both positive acceptance and precise negative policy rejection under the pinned toolchain and sandbox. No scientific or modular application is certified; no new dependencies or license grant are made.
