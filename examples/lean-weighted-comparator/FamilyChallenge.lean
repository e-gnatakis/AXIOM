import FamilyCommon

namespace WeightedIncidence
universe u v

theorem row_length {ι : Type v} (family : List (ι → Bool)) (x : ι) :
    (evalFamily family x).length = family.length := by
  sorry

theorem pair_predicates_length {ι : Type v} (family : List (ι → Bool)) :
    (pairPredicates family).length = pairSlots family.length := by
  sorry

theorem union_member_iff {ι : Type v} (family : List (ι → Bool)) (x : ι) :
    unionMember family x = true ↔ ∃ s ∈ family, s x = true := by
  sorry

theorem pair_eval_count {ι : Type v} (family : List (ι → Bool)) (x : ι) :
    hits (evalFamily (pairPredicates family) x) = pairs (evalFamily family x) := by
  sorry

theorem individual_mass_bridge {α : Type u} {ι : Type v} [Zero α] [Add α] [LE α]
    (laws : OrderedAdditiveLaws α) (points : List (WeightedPoint α ι))
    (family : List (ι → Bool)) :
    genericTotal hits (incidenceRows points family) = individualMass points family := by
  sorry

theorem union_mass_bridge {α : Type u} {ι : Type v} [Zero α] [Add α] [LE α]
    (laws : OrderedAdditiveLaws α) (points : List (WeightedPoint α ι))
    (family : List (ι → Bool)) :
    genericTotal covered (incidenceRows points family) = unionMass points family := by
  sorry

theorem pair_mass_bridge {α : Type u} {ι : Type v} [Zero α] [Add α] [LE α]
    (laws : OrderedAdditiveLaws α) (points : List (WeightedPoint α ι))
    (family : List (ι → Bool)) :
    genericTotal pairs (incidenceRows points family) = pairMass points family := by
  sorry

theorem column_weighted_bound {α : Type u} {ι : Type v} [Zero α] [Add α] [LE α]
    (laws : OrderedAdditiveLaws α) (points : List (WeightedPoint α ι))
    (family : List (ι → Bool)) :
    individualMass points family ≤ unionMass points family + pairMass points family := by
  sorry

end WeightedIncidence
