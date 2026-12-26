import GenericCommon

namespace WeightedIncidence
universe u v

abbrev WeightedPoint (α : Type u) (ι : Type v) [Zero α] [LE α] :=
  {w : α // 0 ≤ w} × ι

def evalFamily {ι : Type v} (family : List (ι → Bool)) (x : ι) : List Bool :=
  family.map (fun s => s x)

def incidenceRows {α : Type u} {ι : Type v} [Zero α] [LE α]
    (points : List (WeightedPoint α ι)) (family : List (ι → Bool)) :
    List (GenericRow α) :=
  points.map (fun entry => (entry.1, evalFamily family entry.2))

def selectWeight {α : Type u} [Zero α] (w : α) : Bool → α
  | false => 0
  | true => w

def mass {α : Type u} {ι : Type v} [Zero α] [Add α] [LE α] :
    List (WeightedPoint α ι) → (ι → Bool) → α
  | [], _ => 0
  | (w, x) :: rest, s => selectWeight w.val (s x) + mass rest s

def individualMass {α : Type u} {ι : Type v} [Zero α] [Add α] [LE α]
    (points : List (WeightedPoint α ι)) : List (ι → Bool) → α
  | [] => 0
  | s :: rest => mass points s + individualMass points rest

def unionMember {ι : Type v} : List (ι → Bool) → ι → Bool
  | [], _ => false
  | s :: rest, x => s x || unionMember rest x

def pairPredicates {ι : Type v} : List (ι → Bool) → List (ι → Bool)
  | [] => []
  | s :: rest => rest.map (fun t x => s x && t x) ++ pairPredicates rest

def pairSlots : Nat → Nat
  | 0 => 0
  | n + 1 => n + pairSlots n

def unionMass {α : Type u} {ι : Type v} [Zero α] [Add α] [LE α]
    (points : List (WeightedPoint α ι)) (family : List (ι → Bool)) : α :=
  mass points (unionMember family)

def pairMass {α : Type u} {ι : Type v} [Zero α] [Add α] [LE α]
    (points : List (WeightedPoint α ι)) (family : List (ι → Bool)) : α :=
  individualMass points (pairPredicates family)

end WeightedIncidence
