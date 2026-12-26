import PrimeCommon

namespace PrimeCancellation

theorem two_divisor_prime : DivisorPrime 2 := by
  refine ⟨by decide, ?_⟩
  intro d hd
  have hb : d ≤ 2 := Nat.le_of_dvd (by decide) hd
  have hn : d ≠ 0 := by
    intro hz
    subst d
    simp at hd
  omega

theorem gcd_one_cancel (p u f : Int) (hg : Int.gcd p u = 1)
    (hd : p ∣ u * f) : p ∣ f := by
  have hd' : p ∣ (Int.gcd p u : Int) * f :=
    (Int.dvd_gcd_mul_iff_dvd_mul (k := p) (n := u) (m := f)).mpr hd
  simpa [hg] using hd'

theorem divisor_prime_gcd_one (p : Nat) (u : Int) (hp : DivisorPrime p)
    (hn : ¬ ((p : Int) ∣ u)) : Int.gcd (p : Int) u = 1 := by
  have hd : Int.gcd (p : Int) u ∣ p :=
    Int.natCast_dvd_natCast.mp (Int.gcd_dvd_left (p : Int) u)
  rcases hp.2 _ hd with h | h
  · exact h
  · exact False.elim (hn (by simpa only [h] using Int.gcd_dvd_right (p : Int) u))

theorem divisor_prime_cancel (p : Nat) (u f : Int) (hp : DivisorPrime p)
    (hn : ¬ ((p : Int) ∣ u)) (hd : (p : Int) ∣ u * f) : (p : Int) ∣ f := by
  exact gcd_one_cancel (p : Int) u f (divisor_prime_gcd_one p u hp hn) hd

theorem gcd_one_bezout_signed (p : Nat) (u : Int) (hg : Int.gcd (p : Int) u = 1) :
    ∃ a b : Int, (p : Int) * a + u * b = 1 := by
  have hn : Nat.gcd p u.natAbs = 1 := by
    simpa [Int.gcd_eq_natAbs_gcd_natAbs] using hg
  let a := (Nat.extendedGcd p u.natAbs).coeffA
  let b := (Nat.extendedGcd p u.natAbs).coeffB
  have hb := Nat.extendedGcd_bezout p u.natAbs
  rw [hn] at hb
  change (1 : Int) = (p : Int) * a + (u.natAbs : Int) * b at hb
  rcases Int.natAbs_eq u with hu | hu
  · refine ⟨a, b, ?_⟩
    calc
      (p : Int) * a + u * b = (p : Int) * a + (u.natAbs : Int) * b :=
        congrArg (fun z => (p : Int) * a + z * b) hu
      _ = 1 := hb.symm
  · refine ⟨a, -b, ?_⟩
    calc
      (p : Int) * a + u * (-b) =
        (p : Int) * a + (-(u.natAbs : Int)) * (-b) :=
          congrArg (fun z => (p : Int) * a + z * (-b)) hu
      _ = (p : Int) * a + (u.natAbs : Int) * b := by
        simp only [Int.neg_mul, Int.mul_neg, Int.neg_neg]
      _ = 1 := hb.symm

theorem divisor_prime_bezout_signed (p : Nat) (u : Int) (hp : DivisorPrime p)
    (hn : ¬ ((p : Int) ∣ u)) : ∃ a b : Int, (p : Int) * a + u * b = 1 := by
  exact gcd_one_bezout_signed p u (divisor_prime_gcd_one p u hp hn)

theorem sub_prime_nat_not_dvd (p r : Nat) (hr : 0 < r) (hlt : r < p) :
    ¬ ((p : Int) ∣ (r : Int)) := by
  intro hd
  exact Nat.not_le_of_lt hlt (Nat.le_of_dvd hr (Int.natCast_dvd_natCast.mp hd))

theorem divisor_prime_subrange_power_gcd_one (p r k : Nat) (hp : DivisorPrime p)
    (hr : 0 < r) (hlt : r < p) : Int.gcd (p : Int) ((r : Int) ^ k) = 1 := by
  exact Int.gcd_pow_right_of_gcd_eq_one (divisor_prime_gcd_one p (r : Int) hp
    (sub_prime_nat_not_dvd p r hr hlt))

theorem divisor_prime_product_gcd_one (p : Nat) (factors : List Int) (hp : DivisorPrime p) :
    (∀ u ∈ factors, ¬ ((p : Int) ∣ u)) → Int.gcd (p : Int) factors.prod = 1 := by
  induction factors with
  | nil =>
    intro _
    simp
  | cons u rest ih =>
    intro h
    have hu := divisor_prime_gcd_one p u hp (h u List.mem_cons_self)
    have hrest := ih (fun v hv => h v (List.mem_cons_of_mem u hv))
    change Int.gcd (p : Int) (u * rest.prod) = 1
    rw [Int.gcd_mul_right_right_of_gcd_eq_one hu]
    exact hrest

theorem divisor_prime_product_cancel (p : Nat) (factors : List Int) (f : Int)
    (hp : DivisorPrime p) (h : ∀ u ∈ factors, ¬ ((p : Int) ∣ u))
    (hd : (p : Int) ∣ factors.prod * f) : (p : Int) ∣ f := by
  exact gcd_one_cancel (p : Int) factors.prod f (divisor_prime_product_gcd_one p factors hp h) hd

theorem composite_cancellation_counterexample :
    ¬ ((6 : Int) ∣ 2) ∧ ((6 : Int) ∣ (2 * 3 : Int)) ∧ ¬ ((6 : Int) ∣ 3) := by
  decide

end PrimeCancellation
