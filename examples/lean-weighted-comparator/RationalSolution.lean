import RationalCommon
import Solution

namespace WeightedIncidence

theorem weighted_bound_rat (rows : List RationalRow) :
    ratTotalHits rows ≤ ratTotalCovered rows + ratTotalPairs rows := by
  induction rows with
  | nil =>
    simpa only [ratTotalHits, ratTotalCovered, ratTotalPairs, Rat.add_zero] using
      (Rat.le_refl (a := (0 : Rat)))
  | cons entry rest ih =>
    cases entry with
    | mk w row =>
      have hn : (hits row : Rat) ≤ ((covered row + pairs row : Nat) : Rat) :=
        Rat.natCast_le_natCast.mpr (row_bound row)
      rw [Rat.natCast_add] at hn
      have hr := Rat.mul_le_mul_of_nonneg_left hn w.property
      rw [Rat.mul_add] at hr
      simp only [ratTotalHits, ratTotalCovered, ratTotalPairs]
      calc
        w.val * (hits row : Rat) + ratTotalHits rest ≤
            (w.val * (covered row : Rat) + w.val * (pairs row : Rat)) +
              ratTotalHits rest := Rat.add_le_add_right.mpr hr
        _ ≤ (w.val * (covered row : Rat) + w.val * (pairs row : Rat)) +
              (ratTotalCovered rest + ratTotalPairs rest) := Rat.add_le_add_left.mpr ih
        _ = (w.val * (covered row : Rat) + ratTotalCovered rest) +
              (w.val * (pairs row : Rat) + ratTotalPairs rest) := by
            simp only [Rat.add_assoc, Rat.add_comm, Rat.add_left_comm]

theorem signed_weight_counterexample :
    ¬ ((-1 : Rat) * (hits [true, true, true] : Rat) ≤
      (-1 : Rat) * (covered [true, true, true] : Rat) +
        (-1 : Rat) * (pairs [true, true, true] : Rat)) := by
  intro h
  change ((-1 : Int) : Rat) * ((3 : Int) : Rat) ≤
    ((-1 : Int) : Rat) * ((1 : Int) : Rat) +
      ((-1 : Int) : Rat) * ((3 : Int) : Rat) at h
  have hc : (((-1 : Int) * 3 : Int) : Rat) ≤
      (((-1 : Int) * 1 + (-1 : Int) * 3 : Int) : Rat) := by
    simpa only [Rat.intCast_mul, Rat.intCast_add] using h
  have hi := Rat.intCast_le_intCast.mp hc
  omega

end WeightedIncidence
