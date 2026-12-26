import Common

namespace PrimeCancellation

theorem two_divisor_prime : DivisorPrime 2 := by
  sorry

theorem gcd_one_cancel (p u f : Int) (hg : Int.gcd p u = 1)
    (hd : p ∣ u * f) : p ∣ f := by
  sorry

theorem divisor_prime_gcd_one (p : Nat) (u : Int) (hp : DivisorPrime p)
    (hn : ¬ ((p : Int) ∣ u)) : Int.gcd (p : Int) u = 1 := by
  sorry

theorem divisor_prime_cancel (p : Nat) (u f : Int) (hp : DivisorPrime p)
    (hn : ¬ ((p : Int) ∣ u)) (hd : (p : Int) ∣ u * f) : (p : Int) ∣ f := by
  sorry

theorem gcd_one_bezout_signed (p : Nat) (u : Int) (hg : Int.gcd (p : Int) u = 1) :
    ∃ a b : Int, (p : Int) * a + u * b = 1 := by
  sorry

theorem divisor_prime_bezout_signed (p : Nat) (u : Int) (hp : DivisorPrime p)
    (hn : ¬ ((p : Int) ∣ u)) : ∃ a b : Int, (p : Int) * a + u * b = 1 := by
  sorry

theorem sub_prime_nat_not_dvd (p r : Nat) (hr : 0 < r) (hlt : r < p) :
    ¬ ((p : Int) ∣ (r : Int)) := by
  sorry

theorem divisor_prime_subrange_power_gcd_one (p r k : Nat) (hp : DivisorPrime p)
    (hr : 0 < r) (hlt : r < p) : Int.gcd (p : Int) ((r : Int) ^ k) = 1 := by
  sorry

theorem divisor_prime_product_gcd_one (p : Nat) (factors : List Int) (hp : DivisorPrime p) :
    (∀ u ∈ factors, ¬ ((p : Int) ∣ u)) → Int.gcd (p : Int) factors.prod = 1 := by
  sorry

theorem divisor_prime_product_cancel (p : Nat) (factors : List Int) (f : Int)
    (hp : DivisorPrime p) (h : ∀ u ∈ factors, ¬ ((p : Int) ∣ u))
    (hd : (p : Int) ∣ factors.prod * f) : (p : Int) ∣ f := by
  sorry

theorem composite_cancellation_counterexample :
    ¬ ((6 : Int) ∣ 2) ∧ ((6 : Int) ∣ (2 * 3 : Int)) ∧ ¬ ((6 : Int) ∣ 3) := by
  sorry

end PrimeCancellation
