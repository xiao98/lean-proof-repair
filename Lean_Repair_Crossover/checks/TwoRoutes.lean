import Lean
set_option autoImplicit false
namespace TwoRoutes

-- Both successors of the first decision have a distinct, available witness.
theorem viaP (P Q R : Prop) (hp : P) (_hq : Q) (pr : P → R) (_qr : Q → R) : R := by
  apply pr
  exact hp

theorem viaQ (P Q R : Prop) (_hp : P) (hq : Q) (_pr : P → R) (qr : Q → R) : R := by
  apply qr
  exact hq

-- Remove one input witness while keeping the two first tactics well-typed.
theorem removeP (P Q R : Prop) (hq : Q) (_pr : P → R) (qr : Q → R) : R := by
  apply qr
  exact hq

theorem removeQ (P Q R : Prop) (hp : P) (pr : P → R) (_qr : Q → R) : R := by
  apply pr
  exact hp

-- The old branch cannot be completed uniformly after its witness is removed.
theorem removeP_old_branch : ¬ (∀ P Q R : Prop, Q → (P → R) → (Q → R) → P) := by
  intro candidate
  exact candidate False True True True.intro (fun h => h.elim) (fun h => h)

theorem removeQ_old_branch : ¬ (∀ P Q R : Prop, P → (P → R) → (Q → R) → Q) := by
  intro candidate
  exact candidate True False True True.intro (fun h => h) (fun h => h.elim)

#print axioms viaP
#print axioms viaQ
#print axioms removeP
#print axioms removeQ
#print axioms removeP_old_branch
#print axioms removeQ_old_branch
end TwoRoutes
