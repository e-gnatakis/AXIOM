import Common

namespace IntervalCount

theorem selected_mem_iff (ind : Nat → Bool) (start len i : Nat) :
    i ∈ selected ind start len ↔ start ≤ i ∧ i < start + len ∧ ind i = true := by
  sorry

theorem selected_nodup (ind : Nat → Bool) (start len : Nat) :
    (selected ind start len).Nodup := by
  sorry

theorem selected_split (ind : Nat → Bool) (start m n : Nat) :
    selected ind start (m + n) =
      selected ind start m ++ selected ind (start + m) n := by
  sorry

theorem count_split (ind : Nat → Bool) (start m n : Nat) :
    countRange ind start (m + n) =
      countRange ind start m + countRange ind (start + m) n := by
  sorry

theorem count_mono_length (ind : Nat → Bool) (start m n : Nat) (h : m ≤ n) :
    countRange ind start m ≤ countRange ind start n := by
  sorry

theorem aligned_blocks_bound (ind : Nat → Bool) (start width bound q : Nat) :
    (∀ j < q, countRange ind (start + j * width) width ≤ bound) →
    countRange ind start (q * width) ≤ q * bound := by
  sorry

theorem aligned_remainder_bound (ind : Nat → Bool)
    (start width bound q remainder : Nat) (hr : remainder < width) :
    (∀ j < q + extraBlock remainder, countRange ind (start + j * width) width ≤ bound) →
    countRange ind start (q * width + remainder) ≤ (q + extraBlock remainder) * bound := by
  sorry

theorem aligned_cover_bound (ind : Nat → Bool) (start width bound len : Nat)
    (hw : 0 < width) :
    (∀ j < blockCount len width, countRange ind (start + j * width) width ≤ bound) →
    countRange ind start len ≤ blockCount len width * bound := by
  sorry

theorem dyadic_exact (ind : Nat → Bool) (K : Nat) :
    countRange ind 1 (2 ^ K - 1) = dyadicSum ind K := by
  sorry

theorem dyadic_count_bound (ind : Nat → Bool) (A K : Nat) :
    (∀ k < K, dyadicBlock ind k ≤ A * (k + 1)) →
    2 * countRange ind 1 (2 ^ K - 1) ≤ A * K * (K + 1) := by
  sorry

theorem dyadic_prefix_bound (ind : Nat → Bool) (A K N : Nat) (hN : N ≤ 2 ^ K - 1) :
    (∀ k < K, dyadicBlock ind k ≤ A * (k + 1)) →
    2 * countRange ind 1 N ≤ A * K * (K + 1) := by
  sorry

end IntervalCount
