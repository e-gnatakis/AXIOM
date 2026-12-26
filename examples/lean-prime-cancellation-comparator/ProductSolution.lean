import ProductCommon
import Solution

namespace PrimeCancellation

theorem distinct_divisor_primes_nondiv (p q : Nat) (hp : DivisorPrime p) (hq : DivisorPrime q)
    (hne : p ≠ q) : ¬ ((p : Int) ∣ (q : Int)) := by
  intro hd
  have hnat := Int.natCast_dvd_natCast.mp hd
  rcases hq.2 p hnat with h | h
  · have hp2 := hp.1
    omega
  · exact hne h

theorem distinct_prime_product_dvd (ps : List Nat) (m : Int) :
    ps.Nodup →
    (∀ p ∈ ps, DivisorPrime p) →
    (∀ p ∈ ps, (p : Int) ∣ m) →
    primeProduct ps ∣ m := by
  induction ps with
  | nil =>
    intro _ _ _
    simp [primeProduct]
  | cons p rest ih =>
    intro hN hP hD
    have hn := List.nodup_cons.mp hN
    have hp := hP p List.mem_cons_self
    obtain ⟨c, hc⟩ := ih hn.2
      (fun q hq => hP q (List.mem_cons_of_mem p hq))
      (fun q hq => hD q (List.mem_cons_of_mem p hq))
    have hpD := hD p List.mem_cons_self
    rw [hc] at hpD
    have hUnits : ∀ u ∈ rest.map (fun q : Nat => (q : Int)), ¬ ((p : Int) ∣ u) := by
      intro u hu
      obtain ⟨q, hq, rfl⟩ := List.mem_map.mp hu
      have hne : p ≠ q := by
        intro h
        subst q
        exact hn.1 hq
      exact distinct_divisor_primes_nondiv p q hp (hP q (List.mem_cons_of_mem p hq)) hne
    obtain ⟨d, hd⟩ := divisor_prime_product_cancel p (rest.map (fun q : Nat => (q : Int))) c hp hUnits
      (by simpa only [primeProduct] using hpD)
    refine ⟨d, ?_⟩
    change m = ((p : Int) * primeProduct rest) * d
    calc
      m = primeProduct rest * c := hc
      _ = primeProduct rest * ((p : Int) * d) :=
        congrArg (fun x => primeProduct rest * x) hd
      _ = ((p : Int) * primeProduct rest) * d := by
        rw [Int.mul_comm (p : Int) (primeProduct rest), Int.mul_assoc]

theorem primeProduct_eq_cast (ps : List Nat) : primeProduct ps = (ps.prod : Int) := by
  induction ps with
  | nil => rfl
  | cons p rest ih =>
    change (p : Int) * primeProduct rest = ((p * rest.prod : Nat) : Int)
    rw [ih, Int.natCast_mul]

theorem prime_product_pos (ps : List Nat) : (∀ p ∈ ps, DivisorPrime p) → 0 < ps.prod := by
  induction ps with
  | nil =>
    intro _
    decide
  | cons p rest ih =>
    intro hp
    have hp2 := (hp p List.mem_cons_self).1
    have hr := ih (fun q hq => hp q (List.mem_cons_of_mem p hq))
    change 0 < p * rest.prod
    exact Nat.mul_pos (by omega) hr

theorem distinct_prime_product_abs_le (ps : List Nat) (m : Int) (hm : m ≠ 0)
    (hn : ps.Nodup) (hp : ∀ p ∈ ps, DivisorPrime p)
    (hd : ∀ p ∈ ps, (p : Int) ∣ m) :
    0 < ps.prod ∧ ps.prod ≤ m.natAbs := by
  have hprod := distinct_prime_product_dvd ps m hn hp hd
  have hnat := Int.natAbs_dvd_natAbs.mpr hprod
  rw [primeProduct_eq_cast, Int.natAbs_natCast] at hnat
  exact ⟨prime_product_pos ps hp, Nat.le_of_dvd (Int.natAbs_pos.mpr hm) hnat⟩

theorem repeated_prime_counterexample : DivisorPrime 2 ∧ ((2 : Int) ∣ 2) ∧ ¬ (primeProduct [2, 2] ∣ 2) := by
  exact ⟨two_divisor_prime, by decide, by decide⟩

end PrimeCancellation
