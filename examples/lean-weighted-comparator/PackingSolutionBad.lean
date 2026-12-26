import PackingCommon

namespace WeightedIncidence
universe u v

axiom unpermitted_finite_packing_bound {α : Type u} {ι : Type v}
    [Zero α] [Add α] [LE α] (laws : OrderedAdditiveLaws α)
    (points : List (WeightedPoint α ι)) (family : List (ι → Bool))
    (lower upper : α) :
    (∀ s ∈ family, lower ≤ mass points s) →
    (∀ q ∈ pairPredicates family, mass points q ≤ upper) →
      repeatAdd lower family.length ≤
        universeCapacity points + repeatAdd upper (pairSlots family.length)

theorem finite_packing_bound {α : Type u} {ι : Type v} [Zero α] [Add α] [LE α]
    (laws : OrderedAdditiveLaws α) (points : List (WeightedPoint α ι))
    (family : List (ι → Bool)) (lower upper : α) :
    (∀ s ∈ family, lower ≤ mass points s) →
    (∀ q ∈ pairPredicates family, mass points q ≤ upper) →
      repeatAdd lower family.length ≤
        universeCapacity points + repeatAdd upper (pairSlots family.length) :=
  unpermitted_finite_packing_bound laws points family lower upper

end WeightedIncidence
