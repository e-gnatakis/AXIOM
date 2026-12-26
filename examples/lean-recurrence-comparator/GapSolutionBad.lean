import GeneralCommon
import PrimeCommon

namespace RecurrenceTransfer

axiom unpermitted_no_consecutive_divisible (p : Nat) (u a c d : Nat → Int)
    (hp : PrimeCancellation.DivisorPrime p)
    (recurrence : ∀ k : Nat,
      d (k + 2) * u (k + 2) = a (k + 1) * u (k + 1) - c (k + 1) * u k)
    (hbase : ¬ ((p : Int) ∣ u 0)) (n : Nat) :
    (∀ k : Nat, k < n → ¬ ((p : Int) ∣ c (k + 1))) →
      ¬ ((p : Int) ∣ u n ∧ (p : Int) ∣ u (n + 1))

theorem no_consecutive_divisible (p : Nat) (u a c d : Nat → Int)
    (hp : PrimeCancellation.DivisorPrime p)
    (recurrence : ∀ k : Nat,
      d (k + 2) * u (k + 2) = a (k + 1) * u (k + 1) - c (k + 1) * u k)
    (hbase : ¬ ((p : Int) ∣ u 0)) (n : Nat) :
    (∀ k : Nat, k < n → ¬ ((p : Int) ∣ c (k + 1))) →
      ¬ ((p : Int) ∣ u n ∧ (p : Int) ∣ u (n + 1)) :=
  unpermitted_no_consecutive_divisible p u a c d hp recurrence hbase n

end RecurrenceTransfer
