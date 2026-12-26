import GeneralCommon

namespace RecurrenceTransfer

theorem secondary_step (a c d : Nat → Int) (n : Nat) :
    secondary a c d (n + 2) =
      a (n + 2) * secondary a c d (n + 1) -
      c (n + 2) * d (n + 2) * secondary a c d n := by
  sorry

theorem arbitrary_initial_transfer (u a c d : Nat → Int)
    (recurrence : ∀ k : Nat,
      d (k + 2) * u (k + 2) = a (k + 1) * u (k + 1) - c (k + 1) * u k)
    (n : Nat) :
    «prefix» d n * u (n + 1) =
      u 1 * numerator a c d n - (c 1 * u 0) * secondary a c d n := by
  sorry

theorem divisibility_witness (u a c d : Nat → Int)
    (recurrence : ∀ k : Nat,
      d (k + 2) * u (k + 2) = a (k + 1) * u (k + 1) - c (k + 1) * u k)
    (n : Nat) (p k0 k1 : Int)
    (h0 : u 0 = p * k0) (hn : u (n + 1) = p * k1) :
    u 1 * numerator a c d n =
      p * («prefix» d n * k1 + c 1 * k0 * secondary a c d n) := by
  sorry

end RecurrenceTransfer
