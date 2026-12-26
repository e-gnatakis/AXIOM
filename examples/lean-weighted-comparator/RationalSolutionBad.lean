import RationalCommon

namespace WeightedIncidence

axiom unpermitted_rational_weighted_bound (rows : List RationalRow) :
  ratTotalHits rows ≤ ratTotalCovered rows + ratTotalPairs rows

theorem weighted_bound_rat (rows : List RationalRow) :
    ratTotalHits rows ≤ ratTotalCovered rows + ratTotalPairs rows :=
  unpermitted_rational_weighted_bound rows

end WeightedIncidence
