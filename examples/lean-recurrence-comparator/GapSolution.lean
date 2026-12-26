import GeneralSolution
import PrimeCoreSolution

namespace RecurrenceTransfer

theorem prime_gap_numerator_dvd (p : Nat) (u a c d : Nat → Int)
    (hp : PrimeCancellation.DivisorPrime p)
    (recurrence : ∀ k : Nat,
      d (k + 2) * u (k + 2) = a (k + 1) * u (k + 1) - c (k + 1) * u k)
    (n : Nat) (hleft : (p : Int) ∣ u 0) (hright : (p : Int) ∣ u (n + 1))
    (hn : ¬ ((p : Int) ∣ u 1)) :
    (p : Int) ∣ numerator a c d n := by
  rcases hleft with ⟨k0, h0⟩
  rcases hright with ⟨k1, h1⟩
  have hd : (p : Int) ∣ u 1 * numerator a c d n :=
    ⟨«prefix» d n * k1 + c 1 * k0 * secondary a c d n,
      divisibility_witness u a c d recurrence n (p : Int) k0 k1 h0 h1⟩
  exact PrimeCancellation.divisor_prime_cancel p (u 1) (numerator a c d n) hp hn hd

theorem backward_divisibility (p : Nat) (u a c d : Nat → Int)
    (hp : PrimeCancellation.DivisorPrime p)
    (recurrence : ∀ k : Nat,
      d (k + 2) * u (k + 2) = a (k + 1) * u (k + 1) - c (k + 1) * u k)
    (k : Nat) (hcoeff : ¬ ((p : Int) ∣ c (k + 1)))
    (hnext : (p : Int) ∣ u (k + 1)) (hnextnext : (p : Int) ∣ u (k + 2)) :
    (p : Int) ∣ u k := by
  rcases hnext with ⟨k1, h1⟩
  rcases hnextnext with ⟨k2, h2⟩
  have hrec := recurrence k
  rw [h1, h2] at hrec
  have hprod : c (k + 1) * u k =
      (p : Int) * (a (k + 1) * k1 - d (k + 2) * k2) := by
    calc
      c (k + 1) * u k =
          a (k + 1) * ((p : Int) * k1) -
            (a (k + 1) * ((p : Int) * k1) - c (k + 1) * u k) :=
        (Int.sub_sub_self _ _).symm
      _ = a (k + 1) * ((p : Int) * k1) - d (k + 2) * ((p : Int) * k2) := by
        rw [← hrec]
      _ = (p : Int) * (a (k + 1) * k1 - d (k + 2) * k2) := by
        rw [Int.mul_sub]
        have hl : a (k + 1) * ((p : Int) * k1) = (p : Int) * (a (k + 1) * k1) := by ac_rfl
        have hr : d (k + 2) * ((p : Int) * k2) = (p : Int) * (d (k + 2) * k2) := by ac_rfl
        rw [hl, hr]
  exact PrimeCancellation.divisor_prime_cancel p (c (k + 1)) (u k) hp hcoeff
    ⟨a (k + 1) * k1 - d (k + 2) * k2, hprod⟩

theorem no_consecutive_divisible (p : Nat) (u a c d : Nat → Int)
    (hp : PrimeCancellation.DivisorPrime p)
    (recurrence : ∀ k : Nat,
      d (k + 2) * u (k + 2) = a (k + 1) * u (k + 1) - c (k + 1) * u k)
    (hbase : ¬ ((p : Int) ∣ u 0)) (n : Nat) :
    (∀ k : Nat, k < n → ¬ ((p : Int) ∣ c (k + 1))) →
      ¬ ((p : Int) ∣ u n ∧ (p : Int) ∣ u (n + 1)) := by
  induction n with
  | zero =>
    intro _ h
    exact hbase h.1
  | succ n ih =>
    intro hcoeff h
    have hu := backward_divisibility p u a c d hp recurrence n
      (hcoeff n (Nat.lt_succ_self n)) h.1 h.2
    exact ih (fun k hk => hcoeff k (Nat.lt_trans hk (Nat.lt_succ_self n))) ⟨hu, h.1⟩

end RecurrenceTransfer
