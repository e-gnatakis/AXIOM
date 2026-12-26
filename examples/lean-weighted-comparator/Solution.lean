import Common

namespace WeightedIncidence

theorem row_bound (row : List Bool) :
    hits row ≤ covered row + pairs row := by
  induction row with
  | nil => simp [hits, covered, pairs]
  | cons b row ih =>
    cases b with
    | false => simpa [hits, covered, pairs] using ih
    | true =>
      have hp : hits row + 1 ≠ 0 := by omega
      simp only [hits, covered, pairs, if_neg hp]
      omega

theorem weighted_bound (rows : List WeightedRow) :
    totalHits rows ≤ totalCovered rows + totalPairs rows := by
  induction rows with
  | nil => simp [totalHits, totalCovered, totalPairs]
  | cons entry rest ih =>
    cases entry with
    | mk w row =>
      have h := Nat.mul_le_mul_left w (row_bound row)
      rw [Nat.mul_add] at h
      simp only [totalHits, totalCovered, totalPairs]
      calc
        w * hits row + totalHits rest ≤
            (w * covered row + w * pairs row) +
              (totalCovered rest + totalPairs rest) := Nat.add_le_add h ih
        _ = (w * covered row + totalCovered rest) +
              (w * pairs row + totalPairs rest) := by ac_rfl

end WeightedIncidence
