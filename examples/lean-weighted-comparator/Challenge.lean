import Common

namespace WeightedIncidence

theorem row_bound (row : List Bool) :
    hits row ≤ covered row + pairs row := by
  sorry

theorem weighted_bound (rows : List WeightedRow) :
    totalHits rows ≤ totalCovered rows + totalPairs rows := by
  sorry

end WeightedIncidence
