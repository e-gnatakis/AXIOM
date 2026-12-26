import Common

namespace PrimeCancellation

def primeProduct (ps : List Nat) : Int :=
  (ps.map (fun q : Nat => (q : Int))).prod

end PrimeCancellation
