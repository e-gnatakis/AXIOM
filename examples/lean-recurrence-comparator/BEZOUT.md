# Explicit integer cancellation with a supplied Bézout relation

The first theorem takes arbitrary integers p,u,f,k,a,b and the exact premises

    a*p+b*u=1
    u*f=p*k.

By multiplication of the first relation by f, distributivity, and the second relation, it proves

    f=p*(a*f+b*k).

The right side is an explicit integer divisibility witness. There is no division, no primality or nonzero assumption, and no theorem asserting existence of the coefficients a,b. The implication is valid even for p=0 whenever its premises hold.

The second theorem composes this generic implication with the existing arbitrary-initial recurrence witness, without altering the earlier definitions. With the same recurrence and endpoint witnesses u(0)=p*k0 and u(n+1)=p*k1, suppose explicitly that s*p+t*u(1)=1. Then

    F(n)=p*(s*F(n)+t*(Q(n)*k1+c(1)*k0*G(n))).

This is conditional on the supplied integer Bézout relation. It does not derive that relation from any other hypothesis, or claim a result for a particular recurrence, prime range, or scientific problem.

The positive comparator checks both named theorems. The negative control uses an explicitly unpermitted axiom for the identical recurrence witness statement. All four earlier recurrence cases remain required. No extra package dependency or license grant is made.
