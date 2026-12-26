import Lean

namespace IntervalCount

def selected (ind : Nat → Bool) (start len : Nat) : List Nat :=
  (List.range' start len).filter ind

def countRange (ind : Nat → Bool) (start len : Nat) : Nat :=
  (selected ind start len).length

def extraBlock (remainder : Nat) : Nat :=
  if remainder = 0 then 0 else 1

def blockCount (len width : Nat) : Nat :=
  len / width + extraBlock (len % width)

def dyadicBlock (ind : Nat → Bool) (k : Nat) : Nat :=
  countRange ind (2 ^ k) (2 ^ k)

def dyadicSum (ind : Nat → Bool) : Nat → Nat
  | 0 => 0
  | k + 1 => dyadicSum ind k + dyadicBlock ind k

end IntervalCount
