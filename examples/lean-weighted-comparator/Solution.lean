import Common

namespace WeightedIncidence

theorem row_bound (row : List Bool) :
    hits row ≤ covered row + pairs row := by
  induction row with
  | nil => simp [hits, covered, pairs]
  | cons b row ih =>
    cases b with
    | false =>
      change hits row ≤ covered row + pairs row
      exact ih
    | true =>
      have hcov : covered (true :: row) = 1 := by
        unfold covered
        split
        next h =>
          change hits row + 1 = 0 at h
          omega
        next _ => rfl
      change hits row + 1 ≤ covered (true :: row) + (pairs row + hits row)
      rw [hcov]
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
