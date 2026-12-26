# Prime and gcd cancellation comparator fixture

This fixture uses the pinned Lean core integer gcd and divisibility
theory. It defines a natural-number prime by the usual divisor
characterization explicitly in its own namespace: a number at least
two whose natural divisors are one or itself. It does not import a
different library's prime predicate or assert a formal equivalence
with another predicate.

The proposed named theorems establish that two satisfies that
definition; that coprime integer factors can be cancelled in a
divisibility statement; that a divisor-defined natural prime is
coprime to any integer it does not divide; and the resulting prime
cancellation for arbitrary signed integer factors.

The proposed Bézout theorems use the bundled core extended Euclidean
algorithm on the natural-number modulus and the absolute value
of the signed integer. They use its certified coefficient identity,
adjusting the second coefficient for a negative input. The output is
existence of signed coefficients, not a bound on their size or a
primality testing algorithm. For positive natural factors below a divisor-defined prime, the
fixture also establishes nondivisibility and coprimality of arbitrary
natural powers. It extends coprimality and cancellation to finite
lists of signed integer factors, each not divisible by the prime.
A small composite example shows why
the prime hypothesis cannot simply be dropped.

The positive comparator checks all eleven named statements. The
negative control uses an explicitly unpermitted axiom for the
identical prime cancellation statement. Each case must execute
through the pinned dependency-free Lean comparator. No claim
outside these generic arithmetic statements is asserted.
