import RationalCommon

namespace WeightedIncidence

theorem weighted_bound_rat (rows : List RationalRow) :
    ratTotalHits rows ≤ ratTotalCovered rows + ratTotalPairs rows := by
  sorry

theorem signed_weight_counterexample :
    ¬ ((-1 : Rat) * (hits [true, true, true] : Rat) ≤
      (-1 : Rat) * (covered [true, true, true] : Rat) +
        (-1 : Rat) * (pairs [true, true, true] : Rat)) := by
  sorry

end WeightedIncidence
