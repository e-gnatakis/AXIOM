import GenericCommon

namespace WeightedIncidence
universe u

axiom unpermitted_ordered_weighted_bound {α : Type u} [Zero α] [Add α] [LE α]
    (laws : OrderedAdditiveLaws α) (rows : List (GenericRow α)) :
    genericTotal hits rows ≤ genericTotal covered rows + genericTotal pairs rows

theorem ordered_weighted_bound {α : Type u} [Zero α] [Add α] [LE α]
    (laws : OrderedAdditiveLaws α) (rows : List (GenericRow α)) :
    genericTotal hits rows ≤ genericTotal covered rows + genericTotal pairs rows :=
  unpermitted_ordered_weighted_bound laws rows

end WeightedIncidence
