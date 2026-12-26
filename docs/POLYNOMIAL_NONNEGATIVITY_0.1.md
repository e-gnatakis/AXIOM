# Exact univariate polynomial nonnegativity on a closed interval 0.1

This profile checks p(x) ≥ 0 throughout a declared closed rational interval
[a,b], a<b. It is not finite-grid sampling. It accepts one declared variable
and the bounded formal polynomial AST from the identity checker (constants,
variables, addition, multiplication, nonnegative powers); no arbitrary
code, assumptions, division, transcendental functions or statistical
confidence claims.

Normalize the exact polynomial. Substitute x=a+(b−a)t for t∈[0,1]:
if q(t)=Σ q_i t^i has degree n, its Bernstein coefficients are

    b_k = Σ_{i=0}^k q_i · binomial(k,i)/binomial(n,i), k=0,...,n.

This follows from expressing t^i in the degree-n Bernstein basis.
The basis functions binomial(n,k)t^k(1−t)^(n−k) are nonnegative on [0,1]
and sum to one. Therefore all b_k ≥ 0 is sufficient to prove
nonnegativity over the entire interval, including endpoints. A negative
coefficient is **not** evidence of a negative polynomial value.

When coefficients do not certify a region, evaluate the original AST
exactly at its endpoints and midpoint. A genuinely negative rational
value is a REJECTED counterexample. Otherwise, subdivide at the exact
midpoint with de Casteljau's repeated adjacent averages; the left/right
coefficient vectors are the corresponding half-interval Bernstein
representations. Recurse left then right to depth six (at most 127 visited
regions). Each accepted leaf has all nonnegative coefficients. Verify exact
leaf endpoints form a gap-free partition, overlapping only at shared
boundary points; ACCEPTED only if all leaves certify. If any depth-limit
leaf remains unresolved and no negative point is found, return
INCONCLUSIVE. Coverage_complete refers to the interval partition, not
proof when unresolved leaves exist.

Bounds: 64 KiB input, one variable, 127 expression nodes (one shared
synthetic AST node for preflight), depth≤12, reduced rational literals
with numerator magnitude/positive denominator≤10^9, intermediate
degree≤8, 4096-bit normalized arithmetic, 65,536 arithmetic operations,
512 KiB result. Exact strictly increasing interval endpoints. Exceeding
computational bounds yields explicit INCONCLUSIVE with no partial claim;
malformed syntax, pins or invalid intervals exit 2. Raw input/schema
independent pins and optional exact saved-report hash verification.
No scientific truth or canonical admission.

## Actual examples

```sh
S=ede1a57b7da8d7cf8d4736fb1fabdd2a4becb7d790c49a72da8cf9a498f0a9af
axiom-polynomial-nonnegativity examples/polynomial-nonnegativity/square.json --input-sha256 9223e7d1a52349a629a715e98d8208e7d5f45b7a595f530ac97e2faa30fbecde --schema-sha256 "$S" --expect-status ACCEPTED
axiom-polynomial-nonnegativity examples/polynomial-nonnegativity/negative.json --input-sha256 8337f4f936515f59cb8b1e0f3bb68bfd489ac36c7390781e8409f6713e78cc42 --schema-sha256 "$S" --expect-status REJECTED
axiom-polynomial-nonnegativity examples/polynomial-nonnegativity/unresolved.json --input-sha256 721da60e191468661382d397b99b76d970020aa6cb343a732dbb5347ca05cea6 --schema-sha256 "$S" --expect-status INCONCLUSIVE
```

Actual x² on [-1,1]: initial coefficients (1,-1,1) do not certify;
two half-intervals [-1,0] and [0,1] both certify, ACCEPTED. x²−1/4
on [-1,1]: exact original AST evaluation at x=0 gives -1/4, REJECTED.
(3x−1)² on [0,1]: the non-dyadic root at 1/3 yields a persistent
unresolved region at the fixed depth even though the polynomial is a
square. Seven leaves partition the interval, six proven and one
unresolved, INCONCLUSIVE and no counterexample. This is intentionally
incomplete and sound: no false rejection from insufficient bounds.

Expected exact report SHA-256:
- f49f443a64cde39cc98fb2ee68ffc1e436adad6d61d33d6958e2309ee8887b0d
- 6910f30efe207772655601e944306e118fd8989b9761ee8d0041b7cb9e6101f0
- 883bc216734a312eeef74dd1d7599fcd1443b0a2d29a9a11ca6fd4e99c7bad7b

Append both --compare-report and --report-sha256 to recheck exact saved
report bytes. Exit 0 means actual scoped outcome equals independent expected
status (including expected negative or inconclusive), not general positivity
decision or authorization.
