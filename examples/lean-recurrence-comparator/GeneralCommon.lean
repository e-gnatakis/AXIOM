import Common

namespace RecurrenceTransfer

def secondaryPair (a c d : Nat → Int) : Nat → Int × Int
  | 0 => (0, 1)
  | n + 1 =>
    let q := secondaryPair a c d n
    (q.2, a (n + 2) * q.2 - c (n + 2) * d (n + 2) * q.1)

def secondary (a c d : Nat → Int) (n : Nat) : Int :=
  (secondaryPair a c d n).1

end RecurrenceTransfer
