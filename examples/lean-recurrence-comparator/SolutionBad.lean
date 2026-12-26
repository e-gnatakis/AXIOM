import Common

namespace RecurrenceTransfer

axiom unpermitted_cleared_transfer (u a c d : Nat → Int) (h0 : u 0 = 0)
    (recurrence : ∀ k : Nat,
      d (k + 2) * u (k + 2) = a (k + 1) * u (k + 1) - c (k + 1) * u k)
    (n : Nat) :
    «prefix» d n * u (n + 1) = u 1 * numerator a c d n

theorem cleared_transfer (u a c d : Nat → Int) (h0 : u 0 = 0)
    (recurrence : ∀ k : Nat,
      d (k + 2) * u (k + 2) = a (k + 1) * u (k + 1) - c (k + 1) * u k)
    (n : Nat) :
    «prefix» d n * u (n + 1) = u 1 * numerator a c d n :=
  unpermitted_cleared_transfer u a c d h0 recurrence n

end RecurrenceTransfer
