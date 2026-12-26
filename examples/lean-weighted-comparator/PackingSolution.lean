import PackingCommon
import FamilySolution

namespace WeightedIncidence
universe u v

theorem mass_le_universe {α : Type u} {ι : Type v} [Zero α] [Add α] [LE α]
    (laws : OrderedAdditiveLaws α) (points : List (WeightedPoint α ι))
    (s : ι → Bool) : mass points s ≤ universeCapacity points := by
  induction points with
  | nil =>
    change (0 : α) ≤ 0
    exact laws.le_refl _
  | cons entry rest ih =>
    cases entry with
    | mk w x =>
      change selectWeight w.val (s x) + mass rest s ≤
        w.val + universeCapacity rest
      have hw : selectWeight w.val (s x) ≤ w.val := by
        cases h : s x with
        | false =>
          change 0 ≤ w.val
          exact w.property
        | true =>
          change w.val ≤ w.val
          exact laws.le_refl _
      exact laws.add_mono hw ih

theorem individual_mass_lower {α : Type u} {ι : Type v} [Zero α] [Add α] [LE α]
    (laws : OrderedAdditiveLaws α) (points : List (WeightedPoint α ι))
    (family : List (ι → Bool)) (lower : α) :
    (∀ s ∈ family, lower ≤ mass points s) →
      repeatAdd lower family.length ≤ individualMass points family := by
  induction family with
  | nil =>
    intro _
    change (0 : α) ≤ 0
    exact laws.le_refl _
  | cons s rest ih =>
    intro h
    have hs : lower ≤ mass points s := h s List.mem_cons_self
    have hrest : ∀ t ∈ rest, lower ≤ mass points t :=
      fun t ht => h t (List.mem_cons_of_mem s ht)
    have htail := ih hrest
    change repeatAdd lower rest.length + lower ≤
      mass points s + individualMass points rest
    rw [laws.add_comm (repeatAdd lower rest.length) lower]
    exact laws.add_mono hs htail

theorem individual_mass_upper {α : Type u} {ι : Type v} [Zero α] [Add α] [LE α]
    (laws : OrderedAdditiveLaws α) (points : List (WeightedPoint α ι))
    (family : List (ι → Bool)) (upper : α) :
    (∀ s ∈ family, mass points s ≤ upper) →
      individualMass points family ≤ repeatAdd upper family.length := by
  induction family with
  | nil =>
    intro _
    change (0 : α) ≤ 0
    exact laws.le_refl _
  | cons s rest ih =>
    intro h
    have hs : mass points s ≤ upper := h s List.mem_cons_self
    have hrest : ∀ t ∈ rest, mass points t ≤ upper :=
      fun t ht => h t (List.mem_cons_of_mem s ht)
    have htail := ih hrest
    change mass points s + individualMass points rest ≤
      repeatAdd upper rest.length + upper
    rw [laws.add_comm (repeatAdd upper rest.length) upper]
    exact laws.add_mono hs htail

theorem finite_packing_bound {α : Type u} {ι : Type v} [Zero α] [Add α] [LE α]
    (laws : OrderedAdditiveLaws α) (points : List (WeightedPoint α ι))
    (family : List (ι → Bool)) (lower upper : α) :
    (∀ s ∈ family, lower ≤ mass points s) →
    (∀ q ∈ pairPredicates family, mass points q ≤ upper) →
      repeatAdd lower family.length ≤
        universeCapacity points + repeatAdd upper (pairSlots family.length) := by
  intro hLower hUpper
  have hlo := individual_mass_lower laws points family lower hLower
  have hhi := individual_mass_upper laws points (pairPredicates family) upper hUpper
  have hpair : pairMass points family ≤ repeatAdd upper (pairSlots family.length) := by
    change individualMass points (pairPredicates family) ≤
      repeatAdd upper (pairSlots family.length)
    rw [← pair_predicates_length family]
    exact hhi
  have hu : unionMass points family ≤ universeCapacity points := by
    exact mass_le_universe laws points (unionMember family)
  exact laws.le_trans hlo
    (laws.le_trans (column_weighted_bound laws points family) (laws.add_mono hu hpair))

theorem finite_packing_impossible {α : Type u} {ι : Type v} [Zero α] [Add α] [LE α]
    (laws : OrderedAdditiveLaws α) (points : List (WeightedPoint α ι))
    (family : List (ι → Bool)) (lower upper : α) :
    (∀ s ∈ family, lower ≤ mass points s) →
    (∀ q ∈ pairPredicates family, mass points q ≤ upper) →
    (¬ (repeatAdd lower family.length ≤
      universeCapacity points + repeatAdd upper (pairSlots family.length))) →
    False := by
  intro hLower hUpper hImpossible
  exact hImpossible (finite_packing_bound laws points family lower upper hLower hUpper)

end WeightedIncidence
