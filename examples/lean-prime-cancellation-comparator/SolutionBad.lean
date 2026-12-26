import Common

namespace PrimeCancellation

axiom unpermitted_divisor_prime_cancel (p : Nat) (u f : Int) (hp : DivisorPrime p)
    (hn : ¬ ((p : Int) ∣ u)) (hd : (p : Int) ∣ u * f) : (p : Int) ∣ f

theorem divisor_prime_cancel (p : Nat) (u f : Int) (hp : DivisorPrime p)
    (hn : ¬ ((p : Int) ∣ u)) (hd : (p : Int) ∣ u * f) : (p : Int) ∣ f :=
  unpermitted_divisor_prime_cancel p u f hp hn hd

end PrimeCancellation
