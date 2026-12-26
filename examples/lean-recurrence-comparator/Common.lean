import Lean

namespace RecurrenceTransfer

def «prefix» (d : Nat → Int) : Nat → Int
  | 0 => 1
  | n + 1 => «prefix» d n * d (n + 2)

def numeratorPair (a c d : Nat → Int) : Nat → Int × Int
  | 0 => (1, a 1)
  | n + 1 =>
    let p := numeratorPair a c d n
    (p.2, a (n + 2) * p.2 - c (n + 2) * d (n + 2) * p.1)

def numerator (a c d : Nat → Int) (n : Nat) : Int :=
  (numeratorPair a c d n).1

end RecurrenceTransfer
