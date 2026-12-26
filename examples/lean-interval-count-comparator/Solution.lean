import Common

namespace IntervalCount

theorem selected_mem_iff (ind : Nat → Bool) (start len i : Nat) :
    i ∈ selected ind start len ↔ start ≤ i ∧ i < start + len ∧ ind i = true := by
  simp only [selected, List.mem_filter, List.mem_range'_1, and_assoc]

theorem selected_nodup (ind : Nat → Bool) (start len : Nat) :
    (selected ind start len).Nodup := by
  unfold selected
  exact List.Nodup.sublist List.filter_sublist (List.nodup_range' 1)

theorem selected_split (ind : Nat → Bool) (start m n : Nat) :
    selected ind start (m + n) =
      selected ind start m ++ selected ind (start + m) n := by
  have hr : List.range' start (m + n) =
      List.range' start m ++ List.range' (start + m) n := by
    apply List.range'_eq_append_iff.mpr
    refine ⟨m, by omega, rfl, ?_⟩
    simp
  unfold selected
  rw [hr, List.filter_append]

theorem count_split (ind : Nat → Bool) (start m n : Nat) :
    countRange ind start (m + n) =
      countRange ind start m + countRange ind (start + m) n := by
  unfold countRange
  rw [selected_split, List.length_append]

theorem count_mono_length (ind : Nat → Bool) (start m n : Nat) (h : m ≤ n) :
    countRange ind start m ≤ countRange ind start n := by
  obtain ⟨k, rfl⟩ := Nat.exists_eq_add_of_le h
  rw [count_split]
  omega

theorem aligned_blocks_bound (ind : Nat → Bool) (start width bound q : Nat) :
    (∀ j < q, countRange ind (start + j * width) width ≤ bound) →
    countRange ind start (q * width) ≤ q * bound := by
  induction q with
  | zero =>
    intro _
    simp [countRange, selected]
  | succ q ih =>
    intro h
    have hp := ih (fun j hj => h j (by omega))
    have hq := h q (Nat.lt_succ_self _)
    rw [Nat.succ_mul q width, Nat.succ_mul q bound, count_split]
    exact Nat.add_le_add hp hq

theorem aligned_remainder_bound (ind : Nat → Bool)
    (start width bound q remainder : Nat) (hr : remainder < width) :
    (∀ j < q + extraBlock remainder, countRange ind (start + j * width) width ≤ bound) →
    countRange ind start (q * width + remainder) ≤ (q + extraBlock remainder) * bound := by
  intro h
  by_cases hz : remainder = 0
  · subst remainder
    have hp := aligned_blocks_bound ind start width bound q (fun j hj =>
      h j (by simpa [extraBlock] using hj))
    simpa [extraBlock] using hp
  · have he : extraBlock remainder = 1 := by simp [extraBlock, hz]
    have hp := aligned_blocks_bound ind start width bound q (fun j hj =>
      h j (by rw [he]; omega))
    have hnext := h q (by rw [he]; omega)
    have hrem := Nat.le_trans
      (count_mono_length ind (start + q * width) remainder width (Nat.le_of_lt hr))
      hnext
    rw [count_split, he, Nat.add_mul, Nat.one_mul]
    exact Nat.add_le_add hp hrem

theorem aligned_cover_bound (ind : Nat → Bool) (start width bound len : Nat)
    (hw : 0 < width) :
    (∀ j < blockCount len width, countRange ind (start + j * width) width ≤ bound) →
    countRange ind start len ≤ blockCount len width * bound := by
  intro h
  have he : (len / width) * width + len % width = len := by
    rw [Nat.mul_comm (len / width) width]
    exact Nat.div_add_mod len width
  have h' := aligned_remainder_bound ind start width bound (len / width) (len % width)
    (Nat.mod_lt len hw) h
  rw [he] at h'
  exact h'

theorem dyadic_exact (ind : Nat → Bool) (K : Nat) :
    countRange ind 1 (2 ^ K - 1) = dyadicSum ind K := by
  induction K with
  | zero => rfl
  | succ K ih =>
    have hp : 0 < 2 ^ K := Nat.two_pow_pos K
    have hlen : 2 ^ (K + 1) - 1 = (2 ^ K - 1) + 2 ^ K := by
      rw [Nat.pow_succ]
      omega
    have hstart : 1 + (2 ^ K - 1) = 2 ^ K := by omega
    change countRange ind 1 (2 ^ (K + 1) - 1) = dyadicSum ind K + dyadicBlock ind K
    rw [hlen, count_split, ih, hstart, dyadicBlock]

private theorem doubled_dyadic_sum_bound (ind : Nat → Bool) (A K : Nat) :
    (∀ k < K, dyadicBlock ind k ≤ A * (k + 1)) →
    2 * dyadicSum ind K ≤ A * K * (K + 1) := by
  induction K with
  | zero =>
    intro _
    simp [dyadicSum]
  | succ K ih =>
    intro h
    have hp := ih (fun k hk => h k (by omega))
    have hlast := h K (Nat.lt_succ_self _)
    have hcalc : A * (K + 1) * (K + 2) =
        A * K * (K + 1) + 2 * (A * (K + 1)) := by
      calc
        A * (K + 1) * (K + 2) =
          A * (K + 1) * K + A * (K + 1) * 2 := Nat.mul_add _ _ _
        _ = A * K * (K + 1) + 2 * (A * (K + 1)) := by
          rw [Nat.mul_right_comm A (K + 1) K, Nat.mul_comm (A * (K + 1)) 2]
    change 2 * (dyadicSum ind K + dyadicBlock ind K) ≤ A * (K + 1) * (K + 2)
    rw [Nat.mul_add, hcalc]
    exact Nat.add_le_add hp (Nat.mul_le_mul_left 2 hlast)

theorem dyadic_count_bound (ind : Nat → Bool) (A K : Nat) :
    (∀ k < K, dyadicBlock ind k ≤ A * (k + 1)) →
    2 * countRange ind 1 (2 ^ K - 1) ≤ A * K * (K + 1) := by
  intro h
  rw [dyadic_exact]
  exact doubled_dyadic_sum_bound ind A K h

theorem dyadic_prefix_bound (ind : Nat → Bool) (A K N : Nat) (hN : N ≤ 2 ^ K - 1) :
    (∀ k < K, dyadicBlock ind k ≤ A * (k + 1)) →
    2 * countRange ind 1 N ≤ A * K * (K + 1) := by
  intro h
  exact Nat.le_trans (Nat.mul_le_mul_left 2 (count_mono_length ind 1 N (2 ^ K - 1) hN))
    (dyadic_count_bound ind A K h)

end IntervalCount
