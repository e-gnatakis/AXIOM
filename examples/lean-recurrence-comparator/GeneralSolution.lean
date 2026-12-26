import GeneralCommon
import Solution

namespace RecurrenceTransfer

theorem secondary_step (a c d : Nat → Int) (n : Nat) :
    secondary a c d (n + 2) =
      a (n + 2) * secondary a c d (n + 1) -
      c (n + 2) * d (n + 2) * secondary a c d n := by
  rfl

private theorem general_algebra_step (p d e a c u v z t s x y g j : Int)
    (h1 : (p * d) * u = t * x - s * g)
    (h0 : p * v = t * y - s * j)
    (hrec : e * z = a * u - c * v) :
    ((p * d) * e) * z =
      t * (a * x - (c * d) * y) - s * (a * g - (c * d) * j) := by
  calc
    ((p * d) * e) * z = (p * d) * (e * z) := Int.mul_assoc _ _ _
    _ = (p * d) * (a * u - c * v) := by rw [hrec]
    _ = a * ((p * d) * u) - (c * d) * (p * v) := by
      rw [Int.mul_sub]
      have hl : (p * d) * (a * u) = a * ((p * d) * u) := by ac_rfl
      have hr : (p * d) * (c * v) = (c * d) * (p * v) := by ac_rfl
      rw [hl, hr]
    _ = a * (t * x - s * g) - (c * d) * (t * y - s * j) := by rw [h1, h0]
    _ = t * (a * x - (c * d) * y) - s * (a * g - (c * d) * j) := by
      simp only [Int.mul_sub]
      have hax : a * (t * x) = t * (a * x) := by ac_rfl
      have hag : a * (s * g) = s * (a * g) := by ac_rfl
      have hcy : (c * d) * (t * y) = t * ((c * d) * y) := by ac_rfl
      have hcj : (c * d) * (s * j) = s * ((c * d) * j) := by ac_rfl
      rw [hax, hag, hcy, hcj]
      simp only [Int.sub_eq_add_neg, Int.neg_add, Int.neg_neg]
      ac_rfl

private theorem arbitrary_adjacent (u a c d : Nat → Int)
    (recurrence : ∀ k : Nat,
      d (k + 2) * u (k + 2) = a (k + 1) * u (k + 1) - c (k + 1) * u k)
    (n : Nat) :
    («prefix» d n * u (n + 1) =
      u 1 * numerator a c d n - (c 1 * u 0) * secondary a c d n) ∧
    («prefix» d (n + 1) * u (n + 2) =
      u 1 * numerator a c d (n + 1) - (c 1 * u 0) * secondary a c d (n + 1)) := by
  induction n with
  | zero =>
    constructor
    · change (1 : Int) * u 1 = u 1 * 1 - (c 1 * u 0) * 0
      rw [Int.one_mul, Int.mul_one, Int.mul_zero, Int.sub_zero]
    · change (1 * d 2) * u 2 = u 1 * a 1 - (c 1 * u 0) * 1
      have h := recurrence 0
      change d 2 * u 2 = a 1 * u 1 - c 1 * u 0 at h
      calc
        (1 * d 2) * u 2 = d 2 * u 2 := by rw [Int.one_mul]
        _ = a 1 * u 1 - c 1 * u 0 := h
        _ = u 1 * a 1 - (c 1 * u 0) * 1 := by rw [Int.mul_comm (a 1) (u 1), Int.mul_one]
  | succ n ih =>
    constructor
    · exact ih.2
    · change ((«prefix» d n * d (n + 2)) * d (n + 3)) * u (n + 3) =
        u 1 * numerator a c d (n + 2) - (c 1 * u 0) * secondary a c d (n + 2)
      rw [numerator_step, secondary_step]
      exact general_algebra_step («prefix» d n) (d (n + 2)) (d (n + 3))
        (a (n + 2)) (c (n + 2)) (u (n + 2)) (u (n + 1))
        (u (n + 3)) (u 1) (c 1 * u 0)
        (numerator a c d (n + 1)) (numerator a c d n)
        (secondary a c d (n + 1)) (secondary a c d n)
        ih.2 ih.1 (recurrence (n + 1))

theorem arbitrary_initial_transfer (u a c d : Nat → Int)
    (recurrence : ∀ k : Nat,
      d (k + 2) * u (k + 2) = a (k + 1) * u (k + 1) - c (k + 1) * u k)
    (n : Nat) :
    «prefix» d n * u (n + 1) =
      u 1 * numerator a c d n - (c 1 * u 0) * secondary a c d n :=
  (arbitrary_adjacent u a c d recurrence n).1

theorem divisibility_witness (u a c d : Nat → Int)
    (recurrence : ∀ k : Nat,
      d (k + 2) * u (k + 2) = a (k + 1) * u (k + 1) - c (k + 1) * u k)
    (n : Nat) (p k0 k1 : Int)
    (h0 : u 0 = p * k0) (hn : u (n + 1) = p * k1) :
    u 1 * numerator a c d n =
      p * («prefix» d n * k1 + c 1 * k0 * secondary a c d n) := by
  have h := arbitrary_initial_transfer u a c d recurrence n
  rw [h0, hn] at h
  have hm := Int.sub_eq_iff_eq_add.mp h.symm
  calc
    u 1 * numerator a c d n =
        «prefix» d n * (p * k1) + (c 1 * (p * k0)) * secondary a c d n := hm
    _ = p * («prefix» d n * k1 + c 1 * k0 * secondary a c d n) := by
      rw [Int.mul_add]
      have hl : «prefix» d n * (p * k1) = p * («prefix» d n * k1) := by ac_rfl
      have hr : (c 1 * (p * k0)) * secondary a c d n =
          p * (c 1 * k0 * secondary a c d n) := by ac_rfl
      rw [hl, hr]

end RecurrenceTransfer
