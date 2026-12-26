import Lean

namespace WeightedIncidence

def hits : List Bool → Nat
  | [] => 0
  | false :: row => hits row
  | true :: row => hits row + 1

def covered (row : List Bool) : Nat :=
  if hits row = 0 then 0 else 1

def pairs : List Bool → Nat
  | [] => 0
  | false :: row => pairs row
  | true :: row => pairs row + hits row

abbrev WeightedRow := Nat × List Bool

def totalHits : List WeightedRow → Nat
  | [] => 0
  | (w, row) :: rest => w * hits row + totalHits rest

def totalCovered : List WeightedRow → Nat
  | [] => 0
  | (w, row) :: rest => w * covered row + totalCovered rest

def totalPairs : List WeightedRow → Nat
  | [] => 0
  | (w, row) :: rest => w * pairs row + totalPairs rest

end WeightedIncidence
