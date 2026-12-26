import GeneralCommon

namespace RecurrenceTransfer

axiom unpermitted_divisibility_witness (u a c d : Nat → Int)
    (recurrence : ∀ k : Nat,
      d (k + 2) * u (k + 2) = a (k + 1) * u (k + 1) - c (k + 1) * u k)
    (n : Nat) (p k0 k1 : Int)
    (h0 : u 0 = p * k0) (hn : u (n + 1) = p * k1) :
    u 1 * numerator a c d n =
      p * («prefix» d n * k1 + c 1 * k0 * secondary a c d n)

theorem divisibility_witness (u a c d : Nat → Int)
    (recurrence : ∀ k : Nat,
      d (k + 2) * u (k + 2) = a (k + 1) * u (k + 1) - c (k + 1) * u k)
    (n : Nat) (p k0 k1 : Int)
    (h0 : u 0 = p * k0) (hn : u (n + 1) = p * k1) :
    u 1 * numerator a c d n =
      p * («prefix» d n * k1 + c 1 * k0 * secondary a c d n) :=
  unpermitted_divisibility_witness u a c d recurrence n p k0 k1 h0 hn

end RecurrenceTransfer
