import PackingCommon

namespace WeightedIncidence
universe u v

theorem mass_le_universe {α : Type u} {ι : Type v} [Zero α] [Add α] [LE α]
    (laws : OrderedAdditiveLaws α) (points : List (WeightedPoint α ι))
    (s : ι → Bool) : mass points s ≤ universeCapacity points := by
  sorry

theorem individual_mass_lower {α : Type u} {ι : Type v} [Zero α] [Add α] [LE α]
    (laws : OrderedAdditiveLaws α) (points : List (WeightedPoint α ι))
    (family : List (ι → Bool)) (lower : α) :
    (∀ s ∈ family, lower ≤ mass points s) →
      repeatAdd lower family.length ≤ individualMass points family := by
  sorry

theorem individual_mass_upper {α : Type u} {ι : Type v} [Zero α] [Add α] [LE α]
    (laws : OrderedAdditiveLaws α) (points : List (WeightedPoint α ι))
    (family : List (ι → Bool)) (upper : α) :
    (∀ s ∈ family, mass points s ≤ upper) →
      individualMass points family ≤ repeatAdd upper family.length := by
  sorry

theorem finite_packing_bound {α : Type u} {ι : Type v} [Zero α] [Add α] [LE α]
    (laws : OrderedAdditiveLaws α) (points : List (WeightedPoint α ι))
    (family : List (ι → Bool)) (lower upper : α) :
    (∀ s ∈ family, lower ≤ mass points s) →
    (∀ q ∈ pairPredicates family, mass points q ≤ upper) →
      repeatAdd lower family.length ≤
        universeCapacity points + repeatAdd upper (pairSlots family.length) := by
  sorry

theorem finite_packing_impossible {α : Type u} {ι : Type v} [Zero α] [Add α] [LE α]
    (laws : OrderedAdditiveLaws α) (points : List (WeightedPoint α ι))
    (family : List (ι → Bool)) (lower upper : α) :
    (∀ s ∈ family, lower ≤ mass points s) →
    (∀ q ∈ pairPredicates family, mass points q ≤ upper) →
    (¬ (repeatAdd lower family.length ≤
      universeCapacity points + repeatAdd upper (pairSlots family.length))) →
    False := by
  sorry

end WeightedIncidence
