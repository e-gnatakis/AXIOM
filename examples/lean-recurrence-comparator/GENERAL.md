# Arbitrary initial values and explicit divisibility witness

This extension preserves the original recurrence fixture, its definitions and both comparator cases. It uses the same integer-valued sequences and recurrence

    d(k+2) u(k+2) = a(k+1) u(k+1) - c(k+1) u(k).

Unlike the original transfer theorem, this formulation imposes no zero initial value. The original shifted prefix Q(n) and numerator F(n) remain unchanged. A second numerator G(n) obeys the same recursion as F, with G(0)=0 and G(1)=1.

The named theorem proves

    Q(n) u(n+1) = u(1) F(n) - c(1) u(0) G(n).

The proof uses adjacent-pair induction and exact integer arithmetic: distribute, rearrange products by associativity and commutativity, then rearrange signed terms. It uses the existing numerator recurrence, not a division operation.

As a second consequence, given arbitrary integers p,k0,k1 and exact equalities u(0)=p*k0 and u(n+1)=p*k1, the explicit witness is

    u(1) F(n) = p (Q(n) k1 + c(1) k0 G(n)).

This establishes divisibility of the product on the left by the indicated integer, including when p=0. It does not infer a divisibility statement for either factor separately, does not assume or establish primality, and does not establish a field or modular-inverse calculation.

The positive comparator checks the secondary recurrence, arbitrary-initial-value transfer identity and explicit witness. The negative control uses an explicitly unpermitted axiom for the identical witness statement. Both old and both new comparator cases are required. No extra dependencies, license grant or scientific verification claim are made.
