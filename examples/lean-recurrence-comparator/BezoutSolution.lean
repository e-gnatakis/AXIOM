import GeneralSolution

namespace RecurrenceTransfer

theorem bezout_cancel_explicit (p u f k a b : Int)
    (hbez : a * p + b * u = 1) (hprod : u * f = p * k) :
    f = p * (a * f + b * k) := by
  calc
    f = 1 * f := (Int.one_mul _).symm
    _ = (a * p + b * u) * f := congrArg (fun z : Int => z * f) hbez.symm
    _ = (a * p) * f + (b * u) * f := Int.add_mul _ _ _
    _ = p * (a * f) + b * (u * f) := by
      have hl : (a * p) * f = p * (a * f) := by ac_rfl
      have hr : (b * u) * f = b * (u * f) := Int.mul_assoc _ _ _
      rw [hl, hr]
    _ = p * (a * f) + b * (p * k) := by rw [hprod]
    _ = p * (a * f + b * k) := by
      rw [Int.mul_add]
      have h : b * (p * k) = p * (b * k) := by ac_rfl
      rw [h]

theorem recurrence_bezout_witness (u a c d : Nat → Int)
    (recurrence : ∀ k : Nat,
      d (k + 2) * u (k + 2) = a (k + 1) * u (k + 1) - c (k + 1) * u k)
    (n : Nat) (p k0 k1 s t : Int)
    (h0 : u 0 = p * k0) (hn : u (n + 1) = p * k1)
    (hbez : s * p + t * u 1 = 1) :
    numerator a c d n =
      p * (s * numerator a c d n +
        t * («prefix» d n * k1 + c 1 * k0 * secondary a c d n)) := by
  exact bezout_cancel_explicit p (u 1) (numerator a c d n)
    («prefix» d n * k1 + c 1 * k0 * secondary a c d n) s t hbez
    (divisibility_witness u a c d recurrence n p k0 k1 h0 hn)

end RecurrenceTransfer
