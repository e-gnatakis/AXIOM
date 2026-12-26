import FamilyCommon

namespace WeightedIncidence
universe u v

axiom unpermitted_column_weighted_bound {α : Type u} {ι : Type v}
    [Zero α] [Add α] [LE α] (laws : OrderedAdditiveLaws α)
    (points : List (WeightedPoint α ι)) (family : List (ι → Bool)) :
    individualMass points family ≤ unionMass points family + pairMass points family

theorem column_weighted_bound {α : Type u} {ι : Type v} [Zero α] [Add α] [LE α]
    (laws : OrderedAdditiveLaws α) (points : List (WeightedPoint α ι))
    (family : List (ι → Bool)) :
    individualMass points family ≤ unionMass points family + pairMass points family :=
  unpermitted_column_weighted_bound laws points family

end WeightedIncidence
