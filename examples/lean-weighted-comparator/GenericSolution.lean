import GenericCommon
import Solution

namespace WeightedIncidence
universe u

private theorem repeatAdd_add {α : Type u} [Zero α] [Add α] [LE α]
    (laws : OrderedAdditiveLaws α) (w : α) (m n : Nat) :
    repeatAdd w (m + n) = repeatAdd w m + repeatAdd w n := by
  induction n with
  | zero =>
    change repeatAdd w m = repeatAdd w m + 0
    exact (laws.add_zero _).symm
  | succ n ih =>
    change repeatAdd w (m + n) + w = repeatAdd w m + (repeatAdd w n + w)
    rw [ih, laws.add_assoc]

private theorem repeatAdd_nonneg {α : Type u} [Zero α] [Add α] [LE α]
    (laws : OrderedAdditiveLaws α) (w : α) (hw : 0 ≤ w) (n : Nat) :
    0 ≤ repeatAdd w n := by
  induction n with
  | zero =>
    change (0 : α) ≤ 0
    exact laws.le_refl _
  | succ n ih =>
    change 0 ≤ repeatAdd w n + w
    simpa only [laws.zero_add] using laws.add_mono ih hw

private theorem repeatAdd_mono {α : Type u} [Zero α] [Add α] [LE α]
    (laws : OrderedAdditiveLaws α) (w : α) (hw : 0 ≤ w) {m n : Nat}
    (h : m ≤ n) : repeatAdd w m ≤ repeatAdd w n := by
  obtain ⟨k, rfl⟩ := Nat.exists_eq_add_of_le h
  rw [repeatAdd_add laws w m k]
  have hn := repeatAdd_nonneg laws w hw k
  simpa only [laws.add_zero] using laws.add_mono (laws.le_refl (repeatAdd w m)) hn

private theorem add_interleave {α : Type u} [Zero α] [Add α] [LE α]
    (laws : OrderedAdditiveLaws α) (a b c d : α) :
    (a + b) + (c + d) = (a + c) + (b + d) := by
  calc
    (a + b) + (c + d) = a + (b + (c + d)) := laws.add_assoc _ _ _
    _ = a + ((b + c) + d) := congrArg (fun x => a + x) (laws.add_assoc b c d).symm
    _ = a + ((c + b) + d) := congrArg (fun x => a + (x + d)) (laws.add_comm b c)
    _ = a + (c + (b + d)) := congrArg (fun x => a + x) (laws.add_assoc c b d)
    _ = (a + c) + (b + d) := (laws.add_assoc a c (b + d)).symm

theorem ordered_weighted_bound {α : Type u} [Zero α] [Add α] [LE α]
    (laws : OrderedAdditiveLaws α) (rows : List (GenericRow α)) :
    genericTotal hits rows ≤ genericTotal covered rows + genericTotal pairs rows := by
  induction rows with
  | nil =>
    simpa only [genericTotal, laws.add_zero] using laws.le_refl (0 : α)
  | cons entry rest ih =>
    cases entry with
    | mk w row =>
      have hr := repeatAdd_mono laws w.val w.property (row_bound row)
      rw [repeatAdd_add laws] at hr
      simp only [genericTotal]
      calc
        repeatAdd w.val (hits row) + genericTotal hits rest ≤
            (repeatAdd w.val (covered row) + repeatAdd w.val (pairs row)) +
              (genericTotal covered rest + genericTotal pairs rest) := laws.add_mono hr ih
        _ = (repeatAdd w.val (covered row) + genericTotal covered rest) +
              (repeatAdd w.val (pairs row) + genericTotal pairs rest) := add_interleave laws _ _ _ _

private theorem ratOrderedAdditiveLaws : OrderedAdditiveLaws Rat := by
  refine {
    le_refl := fun _ => Rat.le_refl
    le_trans := fun h₁ h₂ => Rat.le_trans h₁ h₂
    add_zero := Rat.add_zero
    zero_add := Rat.zero_add
    add_assoc := Rat.add_assoc
    add_comm := Rat.add_comm
    add_mono := ?_
  }
  intro a b c d hab hcd
  exact Rat.le_trans (Rat.add_le_add_right.mpr hab) (Rat.add_le_add_left.mpr hcd)

theorem repeatAdd_rat (w : Rat) (n : Nat) :
    repeatAdd w n = w * (n : Rat) := by
  induction n with
  | zero =>
    change (0 : Rat) = w * 0
    exact (Rat.mul_zero w).symm
  | succ n ih =>
    change repeatAdd w n + w = w * ((n + 1 : Nat) : Rat)
    rw [ih, Rat.natCast_add, Rat.mul_add]
    change w * (n : Rat) + w = w * (n : Rat) + w * (1 : Rat)
    rw [Rat.mul_one]

private theorem genericTotal_ratHits (rows : List RationalRow) :
    genericTotal (α := Rat) hits rows = ratTotalHits rows := by
  induction rows with
  | nil => rfl
  | cons entry rest ih =>
    cases entry with
    | mk w row =>
      change repeatAdd w.val (hits row) + genericTotal hits rest =
        w.val * (hits row : Rat) + ratTotalHits rest
      rw [repeatAdd_rat, ih]

private theorem genericTotal_ratCovered (rows : List RationalRow) :
    genericTotal (α := Rat) covered rows = ratTotalCovered rows := by
  induction rows with
  | nil => rfl
  | cons entry rest ih =>
    cases entry with
    | mk w row =>
      change repeatAdd w.val (covered row) + genericTotal covered rest =
        w.val * (covered row : Rat) + ratTotalCovered rest
      rw [repeatAdd_rat, ih]

private theorem genericTotal_ratPairs (rows : List RationalRow) :
    genericTotal (α := Rat) pairs rows = ratTotalPairs rows := by
  induction rows with
  | nil => rfl
  | cons entry rest ih =>
    cases entry with
    | mk w row =>
      change repeatAdd w.val (pairs row) + genericTotal pairs rest =
        w.val * (pairs row : Rat) + ratTotalPairs rest
      rw [repeatAdd_rat, ih]

theorem rational_via_generic (rows : List RationalRow) :
    ratTotalHits rows ≤ ratTotalCovered rows + ratTotalPairs rows := by
  have h := ordered_weighted_bound ratOrderedAdditiveLaws rows
  simpa only [genericTotal_ratHits, genericTotal_ratCovered, genericTotal_ratPairs] using h

end WeightedIncidence
