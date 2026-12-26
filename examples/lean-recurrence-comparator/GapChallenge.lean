import GeneralCommon
import PrimeCommon

namespace RecurrenceTransfer

theorem prime_gap_numerator_dvd (p : Nat) (u a c d : Nat → Int)
    (hp : PrimeCancellation.DivisorPrime p)
    (recurrence : ∀ k : Nat,
      d (k + 2) * u (k + 2) = a (k + 1) * u (k + 1) - c (k + 1) * u k)
    (n : Nat) (hleft : (p : Int) ∣ u 0) (hright : (p : Int) ∣ u (n + 1))
    (hn : ¬ ((p : Int) ∣ u 1)) :
    (p : Int) ∣ numerator a c d n := by
  sorry

theorem backward_divisibility (p : Nat) (u a c d : Nat → Int)
    (hp : PrimeCancellation.DivisorPrime p)
    (recurrence : ∀ k : Nat,
      d (k + 2) * u (k + 2) = a (k + 1) * u (k + 1) - c (k + 1) * u k)
    (k : Nat) (hcoeff : ¬ ((p : Int) ∣ c (k + 1)))
    (hnext : (p : Int) ∣ u (k + 1)) (hnextnext : (p : Int) ∣ u (k + 2)) :
    (p : Int) ∣ u k := by
  sorry

theorem no_consecutive_divisible (p : Nat) (u a c d : Nat → Int)
    (hp : PrimeCancellation.DivisorPrime p)
    (recurrence : ∀ k : Nat,
      d (k + 2) * u (k + 2) = a (k + 1) * u (k + 1) - c (k + 1) * u k)
    (hbase : ¬ ((p : Int) ∣ u 0)) (n : Nat) :
    (∀ k : Nat, k < n → ¬ ((p : Int) ∣ c (k + 1))) →
      ¬ ((p : Int) ∣ u n ∧ (p : Int) ∣ u (n + 1)) := by
  sorry

end RecurrenceTransfer
