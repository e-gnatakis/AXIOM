import GenericCommon

namespace WeightedIncidence
universe u

theorem ordered_weighted_bound {α : Type u} [Zero α] [Add α] [LE α]
    (laws : OrderedAdditiveLaws α) (rows : List (GenericRow α)) :
    genericTotal hits rows ≤ genericTotal covered rows + genericTotal pairs rows := by
  sorry

theorem repeatAdd_rat (w : Rat) (n : Nat) :
    repeatAdd w n = w * (n : Rat) := by
  sorry

theorem rational_via_generic (rows : List RationalRow) :
    ratTotalHits rows ≤ ratTotalCovered rows + ratTotalPairs rows := by
  sorry

end WeightedIncidence
