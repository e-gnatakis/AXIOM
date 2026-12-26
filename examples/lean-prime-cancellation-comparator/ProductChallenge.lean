import ProductCommon

namespace PrimeCancellation

theorem distinct_divisor_primes_nondiv (p q : Nat) (hp : DivisorPrime p) (hq : DivisorPrime q)
    (hne : p ≠ q) : ¬ ((p : Int) ∣ (q : Int)) := by
  sorry

theorem distinct_prime_product_dvd (ps : List Nat) (m : Int) :
    ps.Nodup →
    (∀ p ∈ ps, DivisorPrime p) →
    (∀ p ∈ ps, (p : Int) ∣ m) →
    primeProduct ps ∣ m := by
  sorry

theorem primeProduct_eq_cast (ps : List Nat) : primeProduct ps = (ps.prod : Int) := by
  sorry

theorem prime_product_pos (ps : List Nat) : (∀ p ∈ ps, DivisorPrime p) → 0 < ps.prod := by
  sorry

theorem distinct_prime_product_abs_le (ps : List Nat) (m : Int) (hm : m ≠ 0)
    (hn : ps.Nodup) (hp : ∀ p ∈ ps, DivisorPrime p)
    (hd : ∀ p ∈ ps, (p : Int) ∣ m) :
    0 < ps.prod ∧ ps.prod ≤ m.natAbs := by
  sorry

theorem repeated_prime_counterexample : DivisorPrime 2 ∧ ((2 : Int) ∣ 2) ∧ ¬ (primeProduct [2, 2] ∣ 2) := by
  sorry

end PrimeCancellation
