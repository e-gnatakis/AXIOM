import GeneralCommon

namespace RecurrenceTransfer

theorem bezout_cancel_explicit (p u f k a b : Int)
    (hbez : a * p + b * u = 1) (hprod : u * f = p * k) :
    f = p * (a * f + b * k) := by
  sorry

theorem recurrence_bezout_witness (u a c d : Nat → Int)
    (recurrence : ∀ k : Nat,
      d (k + 2) * u (k + 2) = a (k + 1) * u (k + 1) - c (k + 1) * u k)
    (n : Nat) (p k0 k1 s t : Int)
    (h0 : u 0 = p * k0) (hn : u (n + 1) = p * k1)
    (hbez : s * p + t * u 1 = 1) :
    numerator a c d n =
      p * (s * numerator a c d n +
        t * («prefix» d n * k1 + c 1 * k0 * secondary a c d n)) := by
  sorry

end RecurrenceTransfer
