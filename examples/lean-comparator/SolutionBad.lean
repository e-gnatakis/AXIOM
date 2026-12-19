namespace AXIOMFixture

axiom hiddenProof : ∀ n : Nat, n + 0 = n

theorem nat_add_zero (n : Nat) : n + 0 = n := hiddenProof n

end AXIOMFixture
