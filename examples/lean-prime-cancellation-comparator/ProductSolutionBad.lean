import ProductCommon

namespace PrimeCancellation

axiom unpermitted_distinct_prime_product_dvd (ps : List Nat) (m : Int) :
    ps.Nodup →
    (∀ p ∈ ps, DivisorPrime p) →
    (∀ p ∈ ps, (p : Int) ∣ m) →
    primeProduct ps ∣ m

theorem distinct_prime_product_dvd (ps : List Nat) (m : Int) :
    ps.Nodup →
    (∀ p ∈ ps, DivisorPrime p) →
    (∀ p ∈ ps, (p : Int) ∣ m) →
    primeProduct ps ∣ m :=
  unpermitted_distinct_prime_product_dvd ps m

end PrimeCancellation
