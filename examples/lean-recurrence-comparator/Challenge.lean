import Common

namespace RecurrenceTransfer

theorem numerator_step (a c d : Nat → Int) (n : Nat) :
    numerator a c d (n + 2) =
      a (n + 2) * numerator a c d (n + 1) -
      c (n + 2) * d (n + 2) * numerator a c d n := by
  sorry

theorem cleared_transfer (u a c d : Nat → Int) (h0 : u 0 = 0)
    (recurrence : ∀ k : Nat,
      d (k + 2) * u (k + 2) = a (k + 1) * u (k + 1) - c (k + 1) * u k)
    (n : Nat) :
    «prefix» d n * u (n + 1) = u 1 * numerator a c d n := by
  sorry

end RecurrenceTransfer
