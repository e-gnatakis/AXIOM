# Prime divisibility and integer recurrence gaps

This extension composes the prior exact recurrence transfer with the standalone divisor-defined prime cancellation theorem. All terms and coefficients are integers; indices and the prime parameter are natural numbers. The recurrence premise remains

    d(k+2) u(k+2) = a(k+1) u(k+1) - c(k+1) u(k).

The first named theorem assumes that the prime divides u(0) and u(n+1), but not u(1). The previously verified explicit endpoint divisibility witness shows that the prime divides u(1)F(n). Prime cancellation then proves it divides F(n).

The second theorem isolates the backward implication: if the prime divides u(k+1) and u(k+2) and does not divide c(k+1), the recurrence gives an explicit witness for divisibility of c(k+1)u(k). Prime cancellation proves divisibility of u(k).

The third theorem uses induction to exclude two consecutive divisible terms at n,n+1, assuming the prime does not divide u(0) and does not divide c(k+1) for every k<n. This is a finite coefficient window, not a global regularity assumption. Neither the denominator coefficients nor their invertibility are extra premises. There is no modular division, pointwise asymptotic bound, or scientific specialization.

## Source adaptation

The existing standalone prime comparator is unchanged. Its two same-repository proof source files are pinned at commit `43ddde353c6f0d803ad490227cb090583aecbdf7` (merged #105). These are adapted only to avoid collisions between separate projects' Common and Solution module names:

- PrimeCommon.lean is the exact bytes of [standalone Common.lean](https://github.com/e-gnatakis/AXIOM/blob/43ddde353c6f0d803ad490227cb090583aecbdf7/examples/lean-prime-cancellation-comparator/Common.lean), Git blob `146ed2b293899185ae94305046b613acd7d75d06`.
- PrimeCoreSolution.lean is the exact bytes of [standalone Solution.lean](https://github.com/e-gnatakis/AXIOM/blob/43ddde353c6f0d803ad490227cb090583aecbdf7/examples/lean-prime-cancellation-comparator/Solution.lean), Git blob `0bbb5832bad2457e6fbd7e7501c5baf779bd46ae`, except that the first import Common is changed to import PrimeCommon. No theorem proof is changed.

CI hashes the standalone files against these pins and requires exact equality of both adapted files to the specified transformation. There is no new external package dependency. The positive bridge imports the adapted proof and previous recurrence proof, not either challenge. The separately trusted challenge supplies statements; the negative control uses an explicitly unpermitted axiom for the identical no-consecutive-divisibility statement. Every earlier recurrence comparator case remains required. No extra license grant is made.
