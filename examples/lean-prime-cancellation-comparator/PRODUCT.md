# Distinct divisor-prime product

A dependency-free Lean 4.37.0 comparator fixture for the standard finite
product divisibility principle. Each list entry satisfies the explicit
`DivisorPrime` predicate from `Common.lean`. The list must be duplicate-free
and each integer cast must divide an arbitrary signed integer `m`.

The conclusion is that the exact integer product divides `m`. The proof
uses the existing product cancellation theorem and induction on the list.
The product is also identified with the cast of the natural product; its
natural value is positive and at most `m.natAbs` when `m ≠ 0`.
The empty product is 1. A repeated prime counterexample demonstrates why
the distinctness hypothesis matters.

The positive challenge contains only the definitions and theorem statements.
The solution imports the earlier cancellation proof. The negative control
uses a named forbidden axiom with the exact same product theorem statement.

Run, with the pinned toolchain and the repository's AXIOM installation:

```sh
axiom-lean-verify examples/lean-prime-cancellation-comparator --config comparator-product.json --timeout-seconds 300
axiom-lean-verify examples/lean-prime-cancellation-comparator --config comparator-product-bad.json --timeout-seconds 300
```

Expected results are ACCEPTED (exit 0) and REJECTED (exit 1), respectively.
No logarithmic, asymptotic, or real-valued conclusion is part of this fixture.
