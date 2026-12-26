import Common
import Init.Data.Rat

namespace WeightedIncidence

abbrev RationalWeight := {w : Rat // 0 ≤ w}
abbrev RationalRow := RationalWeight × List Bool

def ratTotalHits : List RationalRow → Rat
  | [] => 0
  | (w, row) :: rest => w.val * (hits row : Rat) + ratTotalHits rest

def ratTotalCovered : List RationalRow → Rat
  | [] => 0
  | (w, row) :: rest => w.val * (covered row : Rat) + ratTotalCovered rest

def ratTotalPairs : List RationalRow → Rat
  | [] => 0
  | (w, row) :: rest => w.val * (pairs row : Rat) + ratTotalPairs rest

end WeightedIncidence
