import Lean
import Init.Data.Nat.ExtendedGcd
import Init.Data.Int.Gcd

namespace PrimeCancellation

def DivisorPrime (p : Nat) : Prop :=
  2 ≤ p ∧ ∀ d : Nat, d ∣ p → d = 1 ∨ d = p

end PrimeCancellation
