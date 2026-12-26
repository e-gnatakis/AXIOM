import FamilyCommon

namespace WeightedIncidence
universe u v

def universeCapacity {α : Type u} {ι : Type v} [Zero α] [Add α] [LE α]
    (points : List (WeightedPoint α ι)) : α :=
  mass points (fun _ => true)

end WeightedIncidence
