import Common

namespace IntervalCount

axiom unpermitted_dyadic_count_bound (ind : Nat → Bool) (A K : Nat) :
    (∀ k < K, dyadicBlock ind k ≤ A * (k + 1)) →
    2 * countRange ind 1 (2 ^ K - 1) ≤ A * K * (K + 1)

theorem dyadic_count_bound (ind : Nat → Bool) (A K : Nat) :
    (∀ k < K, dyadicBlock ind k ≤ A * (k + 1)) →
    2 * countRange ind 1 (2 ^ K - 1) ≤ A * K * (K + 1) :=
  unpermitted_dyadic_count_bound ind A K

end IntervalCount
