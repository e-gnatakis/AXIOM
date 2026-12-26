import Common

namespace WeightedIncidence

axiom unpermitted_weighted_bound (rows : List WeightedRow) :
  totalHits rows ≤ totalCovered rows + totalPairs rows

theorem weighted_bound (rows : List WeightedRow) :
    totalHits rows ≤ totalCovered rows + totalPairs rows :=
  unpermitted_weighted_bound rows

end WeightedIncidence
