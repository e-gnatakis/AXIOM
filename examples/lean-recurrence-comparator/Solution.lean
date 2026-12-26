import Common

namespace RecurrenceTransfer

theorem numerator_step (a c d : Nat → Int) (n : Nat) :
    numerator a c d (n + 2) =
      a (n + 2) * numerator a c d (n + 1) -
      c (n + 2) * d (n + 2) * numerator a c d n := by
  rfl

private theorem algebra_step (p d e a c u v z t x y : Int)
    (h1 : (p * d) * u = t * x) (h0 : p * v = t * y)
    (hrec : e * z = a * u - c * v) :
    ((p * d) * e) * z = t * (a * x - (c * d) * y) := by
  calc
    ((p * d) * e) * z = (p * d) * (e * z) := Int.mul_assoc _ _ _
    _ = (p * d) * (a * u - c * v) := by rw [hrec]
    _ = a * ((p * d) * u) - (c * d) * (p * v) := by
      rw [Int.mul_sub]
      have hl : (p * d) * (a * u) = a * ((p * d) * u) := by ac_rfl
      have hr : (p * d) * (c * v) = (c * d) * (p * v) := by ac_rfl
      rw [hl, hr]
    _ = a * (t * x) - (c * d) * (t * y) := by rw [h1, h0]
    _ = t * (a * x - (c * d) * y) := by
      rw [Int.mul_sub]
      have hl : a * (t * x) = t * (a * x) := by ac_rfl
      have hr : (c * d) * (t * y) = t * ((c * d) * y) := by ac_rfl
      rw [hl, hr]

private theorem transfer_adjacent (u a c d : Nat → Int) (h0 : u 0 = 0)
    (recurrence : ∀ k : Nat,
      d (k + 2) * u (k + 2) = a (k + 1) * u (k + 1) - c (k + 1) * u k)
    (n : Nat) :
    («prefix» d n * u (n + 1) = u 1 * numerator a c d n) ∧
    («prefix» d (n + 1) * u (n + 2) = u 1 * numerator a c d (n + 1)) := by
  induction n with
  | zero =>
    constructor
    · change (1 : Int) * u 1 = u 1 * 1
      rw [Int.one_mul, Int.mul_one]
    · change (1 * d 2) * u 2 = u 1 * a 1
      have h := recurrence 0
      change d 2 * u 2 = a 1 * u 1 - c 1 * u 0 at h
      rw [h0, Int.mul_zero, Int.sub_zero] at h
      calc
        (1 * d 2) * u 2 = d 2 * u 2 := by rw [Int.one_mul]
        _ = a 1 * u 1 := h
        _ = u 1 * a 1 := Int.mul_comm _ _
  | succ n ih =>
    constructor
    · exact ih.2
    · change ((«prefix» d n * d (n + 2)) * d (n + 3)) * u (n + 3) =
        u 1 * numerator a c d (n + 2)
      rw [numerator_step]
      exact algebra_step («prefix» d n) (d (n + 2)) (d (n + 3))
        (a (n + 2)) (c (n + 2)) (u (n + 2)) (u (n + 1))
        (u (n + 3)) (u 1) (numerator a c d (n + 1)) (numerator a c d n)
        ih.2 ih.1 (recurrence (n + 1))

theorem cleared_transfer (u a c d : Nat → Int) (h0 : u 0 = 0)
    (recurrence : ∀ k : Nat,
      d (k + 2) * u (k + 2) = a (k + 1) * u (k + 1) - c (k + 1) * u k)
    (n : Nat) :
    «prefix» d n * u (n + 1) = u 1 * numerator a c d n :=
  (transfer_adjacent u a c d h0 recurrence n).1

end RecurrenceTransfer
