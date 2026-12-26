import FamilyCommon
import GenericSolution

namespace WeightedIncidence
universe u v

theorem row_length {ι : Type v} (family : List (ι → Bool)) (x : ι) :
    (evalFamily family x).length = family.length := by
  exact List.length_map _

theorem pair_predicates_length {ι : Type v} (family : List (ι → Bool)) :
    (pairPredicates family).length = pairSlots family.length := by
  induction family with
  | nil => rfl
  | cons s rest ih =>
    change (rest.map (fun t x => s x && t x) ++ pairPredicates rest).length =
      rest.length + pairSlots rest.length
    rw [List.length_append, List.length_map, ih]

theorem union_member_iff {ι : Type v} (family : List (ι → Bool)) (x : ι) :
    unionMember family x = true ↔ ∃ s ∈ family, s x = true := by
  induction family with
  | nil => simp [unionMember]
  | cons s rest ih =>
    change (s x || unionMember rest x) = true ↔ ∃ t ∈ s :: rest, t x = true
    rw [Bool.or_eq_true_iff, ih]
    constructor
    · intro h
      rcases h with hs | ⟨t, ht, hx⟩
      · exact ⟨s, List.mem_cons_self, hs⟩
      · exact ⟨t, List.mem_cons_of_mem s ht, hx⟩
    · rintro ⟨t, ht, hx⟩
      rcases List.mem_cons.mp ht with h | h
      · exact Or.inl (h ▸ hx)
      · exact Or.inr ⟨t, h, hx⟩

private theorem hits_append (xs ys : List Bool) :
    hits (xs ++ ys) = hits xs + hits ys := by
  induction xs with
  | nil =>
    change hits ys = 0 + hits ys
    omega
  | cons b xs ih =>
    cases b with
    | false => exact ih
    | true =>
      change hits (xs ++ ys) + 1 = hits xs + 1 + hits ys
      omega

private theorem hits_map_and (b : Bool) (row : List Bool) :
    hits (row.map (fun t => b && t)) = selectWeight (hits row) b := by
  cases b with
  | false =>
    induction row with
    | nil => rfl
    | cons t row ih =>
      change hits (row.map (fun t => false && t)) = 0
      exact ih
  | true =>
    induction row with
    | nil => rfl
    | cons t row ih =>
      cases t with
      | false => exact ih
      | true =>
        change hits (row.map (fun t => true && t)) + 1 = hits row + 1
        exact congrArg (fun n => n + 1) ih

private theorem hits_intersect_head {ι : Type v} (s : ι → Bool)
    (rest : List (ι → Bool)) (x : ι) :
    hits (evalFamily (rest.map (fun t y => s y && t y)) x) =
      selectWeight (hits (evalFamily rest x)) (s x) := by
  have hm : evalFamily (rest.map (fun t y => s y && t y)) x =
      (evalFamily rest x).map (fun b => s x && b) := by
    simp only [evalFamily, List.map_map, Function.comp_def]
  rw [hm]
  exact hits_map_and (s x) (evalFamily rest x)

theorem pair_eval_count {ι : Type v} (family : List (ι → Bool)) (x : ι) :
    hits (evalFamily (pairPredicates family) x) = pairs (evalFamily family x) := by
  induction family with
  | nil => rfl
  | cons s rest ih =>
    change hits (evalFamily
      (rest.map (fun t y => s y && t y) ++ pairPredicates rest) x) =
      pairs (s x :: evalFamily rest x)
    have hsplit : evalFamily
        (rest.map (fun t y => s y && t y) ++ pairPredicates rest) x =
        evalFamily (rest.map (fun t y => s y && t y)) x ++
          evalFamily (pairPredicates rest) x := by
      simp only [evalFamily, List.map_append]
    rw [hsplit, hits_append, hits_intersect_head, ih]
    cases hs : s x with
    | false =>
      change 0 + pairs (evalFamily rest x) = pairs (evalFamily rest x)
      omega
    | true =>
      change hits (evalFamily rest x) + pairs (evalFamily rest x) =
        pairs (evalFamily rest x) + hits (evalFamily rest x)
      omega

private theorem add_interleave_family {α : Type u} [Zero α] [Add α] [LE α]
    (laws : OrderedAdditiveLaws α) (a b c d : α) :
    (a + b) + (c + d) = (a + c) + (b + d) := by
  calc
    (a + b) + (c + d) = a + (b + (c + d)) := laws.add_assoc _ _ _
    _ = a + ((b + c) + d) := congrArg (fun x => a + x) (laws.add_assoc b c d).symm
    _ = a + ((c + b) + d) := congrArg (fun x => a + (x + d)) (laws.add_comm b c)
    _ = a + (c + (b + d)) := congrArg (fun x => a + x) (laws.add_assoc c b d)
    _ = (a + c) + (b + d) := (laws.add_assoc a c (b + d)).symm

private theorem repeatAdd_hit_cons {α : Type u} [Zero α] [Add α] [LE α]
    (laws : OrderedAdditiveLaws α) (w : α) (b : Bool) (row : List Bool) :
    selectWeight w b + repeatAdd w (hits row) = repeatAdd w (hits (b :: row)) := by
  cases b with
  | false =>
    change 0 + repeatAdd w (hits row) = repeatAdd w (hits row)
    exact laws.zero_add _
  | true =>
    change w + repeatAdd w (hits row) = repeatAdd w (hits row) + w
    exact laws.add_comm _ _

private theorem individualMass_cons_universe {α : Type u} {ι : Type v}
    [Zero α] [Add α] [LE α] (laws : OrderedAdditiveLaws α)
    (w : {w : α // 0 ≤ w}) (x : ι) (points : List (WeightedPoint α ι))
    (family : List (ι → Bool)) :
    individualMass ((w, x) :: points) family =
      repeatAdd w.val (hits (evalFamily family x)) + individualMass points family := by
  induction family with
  | nil =>
    change (0 : α) = 0 + 0
    exact (laws.zero_add _).symm
  | cons s rest ih =>
    change (selectWeight w.val (s x) + mass points s) +
        individualMass ((w, x) :: points) rest =
      repeatAdd w.val (hits (s x :: evalFamily rest x)) +
        (mass points s + individualMass points rest)
    rw [ih]
    calc
      (selectWeight w.val (s x) + mass points s) +
          (repeatAdd w.val (hits (evalFamily rest x)) + individualMass points rest) =
        (selectWeight w.val (s x) + repeatAdd w.val (hits (evalFamily rest x))) +
          (mass points s + individualMass points rest) := add_interleave_family laws _ _ _ _
      _ = repeatAdd w.val (hits (s x :: evalFamily rest x)) +
          (mass points s + individualMass points rest) := by rw [repeatAdd_hit_cons laws]

private theorem individualMass_nil_universe {α : Type u} {ι : Type v}
    [Zero α] [Add α] [LE α] (laws : OrderedAdditiveLaws α)
    (family : List (ι → Bool)) :
    individualMass ([] : List (WeightedPoint α ι)) family = 0 := by
  induction family with
  | nil => rfl
  | cons s rest ih =>
    change 0 + individualMass ([] : List (WeightedPoint α ι)) rest = 0
    rw [ih, laws.zero_add]

theorem individual_mass_bridge {α : Type u} {ι : Type v} [Zero α] [Add α] [LE α]
    (laws : OrderedAdditiveLaws α) (points : List (WeightedPoint α ι))
    (family : List (ι → Bool)) :
    genericTotal hits (incidenceRows points family) = individualMass points family := by
  induction points with
  | nil =>
    change (0 : α) = individualMass ([] : List (WeightedPoint α ι)) family
    exact (individualMass_nil_universe laws family).symm
  | cons entry rest ih =>
    cases entry with
    | mk w x =>
      change repeatAdd w.val (hits (evalFamily family x)) +
          genericTotal hits (incidenceRows rest family) =
        individualMass ((w, x) :: rest) family
      rw [ih, individualMass_cons_universe laws]

private theorem covered_eq_union {ι : Type v} (family : List (ι → Bool)) (x : ι) :
    covered (evalFamily family x) = selectWeight (1 : Nat) (unionMember family x) := by
  induction family with
  | nil => rfl
  | cons s rest ih =>
    change covered (s x :: evalFamily rest x) =
      selectWeight (1 : Nat) (s x || unionMember rest x)
    cases hs : s x with
    | false =>
      change covered (evalFamily rest x) = selectWeight (1 : Nat) (unionMember rest x)
      exact ih
    | true =>
      change covered (true :: evalFamily rest x) = 1
      unfold covered
      split
      next h =>
        change hits (evalFamily rest x) + 1 = 0 at h
        omega
      next _ => rfl

private theorem repeatAdd_indicator {α : Type u} [Zero α] [Add α] [LE α]
    (laws : OrderedAdditiveLaws α) (w : α) (b : Bool) :
    repeatAdd w (selectWeight (1 : Nat) b) = selectWeight w b := by
  cases b with
  | false => rfl
  | true =>
    change 0 + w = w
    exact laws.zero_add _

theorem union_mass_bridge {α : Type u} {ι : Type v} [Zero α] [Add α] [LE α]
    (laws : OrderedAdditiveLaws α) (points : List (WeightedPoint α ι))
    (family : List (ι → Bool)) :
    genericTotal covered (incidenceRows points family) = unionMass points family := by
  induction points with
  | nil => rfl
  | cons entry rest ih =>
    cases entry with
    | mk w x =>
      change repeatAdd w.val (covered (evalFamily family x)) +
          genericTotal covered (incidenceRows rest family) =
        selectWeight w.val (unionMember family x) + mass rest (unionMember family)
      rw [covered_eq_union, repeatAdd_indicator laws, ih]
      simp only [unionMass]

theorem pair_mass_bridge {α : Type u} {ι : Type v} [Zero α] [Add α] [LE α]
    (laws : OrderedAdditiveLaws α) (points : List (WeightedPoint α ι))
    (family : List (ι → Bool)) :
    genericTotal pairs (incidenceRows points family) = pairMass points family := by
  have h : genericTotal pairs (incidenceRows points family) =
      genericTotal hits (incidenceRows points (pairPredicates family)) := by
    induction points with
    | nil => rfl
    | cons entry rest ih =>
      cases entry with
      | mk w x =>
        change repeatAdd w.val (pairs (evalFamily family x)) +
            genericTotal pairs (incidenceRows rest family) =
          repeatAdd w.val (hits (evalFamily (pairPredicates family) x)) +
            genericTotal hits (incidenceRows rest (pairPredicates family))
        rw [pair_eval_count, ih]
  exact h.trans (individual_mass_bridge laws points (pairPredicates family))

theorem column_weighted_bound {α : Type u} {ι : Type v} [Zero α] [Add α] [LE α]
    (laws : OrderedAdditiveLaws α) (points : List (WeightedPoint α ι))
    (family : List (ι → Bool)) :
    individualMass points family ≤ unionMass points family + pairMass points family := by
  have h := ordered_weighted_bound laws (incidenceRows points family)
  rw [individual_mass_bridge laws points family, union_mass_bridge laws points family,
    pair_mass_bridge laws points family] at h
  exact h

end WeightedIncidence
