import RationalCommon

namespace WeightedIncidence
universe u

structure OrderedAdditiveLaws (α : Type u) [Zero α] [Add α] [LE α] : Prop where
  le_refl : ∀ a : α, a ≤ a
  le_trans : ∀ {a b c : α}, a ≤ b → b ≤ c → a ≤ c
  add_zero : ∀ a : α, a + 0 = a
  zero_add : ∀ a : α, 0 + a = a
  add_assoc : ∀ a b c : α, (a + b) + c = a + (b + c)
  add_comm : ∀ a b : α, a + b = b + a
  add_mono : ∀ {a b c d : α}, a ≤ b → c ≤ d → a + c ≤ b + d

abbrev GenericRow (α : Type u) [Zero α] [LE α] :=
  {w : α // 0 ≤ w} × List Bool

def repeatAdd {α : Type u} [Zero α] [Add α] (w : α) : Nat → α
  | 0 => 0
  | n + 1 => repeatAdd w n + w

def genericTotal {α : Type u} [Zero α] [Add α] [LE α]
    (count : List Bool → Nat) : List (GenericRow α) → α
  | [] => 0
  | (w, row) :: rest => repeatAdd w.val (count row) + genericTotal count rest

end WeightedIncidence
