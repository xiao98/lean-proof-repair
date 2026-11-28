import Lean
set_option autoImplicit false
set_option maxHeartbeats 150000
theorem witness_T01 (P Q F W : Prop) (junk : W) : (P) → (Q) → ((P ∧ Q) ∨ (F)) := by
  intro hp hq
  left
  exact ⟨hp, hq⟩

theorem witness_T02 (P Q F W : Prop) (junk : W) : (P) → (Q) → ((F ∧ True) ∨ (P ∧ Q)) := by
  intro hp hq
  right
  exact ⟨hp, hq⟩

theorem witness_T03 (P Q F W : Prop) (junk : W) : (P) → (Q) → ((P ∧ Q) ∨ (False ∨ F)) := by
  intro hp hq
  left
  exact ⟨hp, hq⟩

theorem witness_T04 (P Q F W : Prop) (junk : W) : (P ∧ Q) → ((F) ∨ (Q)) := by
  intro h
  right
  exact h.2

theorem witness_T05 (P Q F W : Prop) (junk : W) : (P ∧ Q) → ((Q) ∨ (F ∧ True)) := by
  intro h
  left
  exact h.2

theorem witness_T06 (P Q F W : Prop) (junk : W) : (P ∧ Q) → ((False ∨ F) ∨ (Q)) := by
  intro h
  right
  exact h.2

theorem witness_T07 (P Q F W : Prop) (junk : W) : (P) → (P → Q) → ((Q) ∨ (F)) := by
  intro hp f
  left
  exact f hp

theorem witness_T08 (P Q F W : Prop) (junk : W) : (P) → (P → Q) → ((F ∧ True) ∨ (Q)) := by
  intro hp f
  right
  exact f hp

theorem witness_T09 (P Q F W : Prop) (junk : W) : (P) → (P → Q) → ((Q) ∨ (False ∨ F)) := by
  intro hp f
  left
  exact f hp

theorem witness_T10 (P Q R F W : Prop) (junk : W) : (P) → (P → Q) → (Q → R) → ((F) ∨ (R)) := by
  intro hp f g
  right
  exact g (f hp)

theorem witness_T11 (P Q R F W : Prop) (junk : W) : (P) → (P → Q) → (Q → R) → ((R) ∨ (F ∧ True)) := by
  intro hp f g
  left
  exact g (f hp)

theorem witness_T12 (P Q R F W : Prop) (junk : W) : (P) → (P → Q) → (Q → R) → ((False ∨ F) ∨ (R)) := by
  intro hp f g
  right
  exact g (f hp)

theorem witness_T13 (P Q F W : Prop) (junk : W) : (P ∨ Q) → ((Q ∨ P) ∨ (F)) := by
  intro h
  left
  exact h.elim Or.inr Or.inl

theorem witness_T14 (P Q F W : Prop) (junk : W) : (P ∨ Q) → ((F ∧ True) ∨ (Q ∨ P)) := by
  intro h
  right
  exact h.elim Or.inr Or.inl

theorem witness_T15 (P Q F W : Prop) (junk : W) : (P ∨ Q) → ((Q ∨ P) ∨ (False ∨ F)) := by
  intro h
  left
  exact h.elim Or.inr Or.inl

theorem witness_T16 (P Q F W : Prop) (junk : W) : (P ∧ Q) → ((F) ∨ (Q ∧ P)) := by
  intro h
  right
  exact ⟨h.2, h.1⟩

theorem witness_T17 (P Q F W : Prop) (junk : W) : (P ∧ Q) → ((Q ∧ P) ∨ (F ∧ True)) := by
  intro h
  left
  exact ⟨h.2, h.1⟩

theorem witness_T18 (P Q F W : Prop) (junk : W) : (P ∧ Q) → ((False ∨ F) ∨ (Q ∧ P)) := by
  intro h
  right
  exact ⟨h.2, h.1⟩

theorem witness_T19 (F W : Prop) (a b : Nat) (junk : W) : (a = b) → ((b = a) ∨ (F)) := by
  intro h
  left
  exact h.symm

theorem witness_T20 (F W : Prop) (a b : Nat) (junk : W) : (a = b) → ((F ∧ True) ∨ (b = a)) := by
  intro h
  right
  exact h.symm

theorem witness_T21 (F W : Prop) (a b : Nat) (junk : W) : (a = b) → ((b = a) ∨ (False ∨ F)) := by
  intro h
  left
  exact h.symm

theorem witness_T22 (F W : Prop) (a b c : Nat) (junk : W) : (a = b) → (b = c) → ((F) ∨ (a = c)) := by
  intro h₁ h₂
  right
  exact h₁.trans h₂

theorem witness_T23 (F W : Prop) (a b c : Nat) (junk : W) : (a = b) → (b = c) → ((a = c) ∨ (F ∧ True)) := by
  intro h₁ h₂
  left
  exact h₁.trans h₂

theorem witness_T24 (F W : Prop) (a b c : Nat) (junk : W) : (a = b) → (b = c) → ((False ∨ F) ∨ (a = c)) := by
  intro h₁ h₂
  right
  exact h₁.trans h₂

theorem countermodel_T01 : ¬ (∀ (P Q F W : Prop), W → (P) → (Q) → (F)) := by
  intro h
  have bad := h True True False True (by simp) (by simp) (by simp)
  simpa using bad

theorem countermodel_T02 : ¬ (∀ (P Q F W : Prop), W → (P) → (Q) → (F ∧ True)) := by
  intro h
  have bad := h True True False True (by simp) (by simp) (by simp)
  simpa using bad

theorem countermodel_T03 : ¬ (∀ (P Q F W : Prop), W → (P) → (Q) → (False ∨ F)) := by
  intro h
  have bad := h True True False True (by simp) (by simp) (by simp)
  simpa using bad

theorem countermodel_T04 : ¬ (∀ (P Q F W : Prop), W → (P ∧ Q) → (F)) := by
  intro h
  have bad := h True True False True (by simp) (by simp)
  simpa using bad

theorem countermodel_T05 : ¬ (∀ (P Q F W : Prop), W → (P ∧ Q) → (F ∧ True)) := by
  intro h
  have bad := h True True False True (by simp) (by simp)
  simpa using bad

theorem countermodel_T06 : ¬ (∀ (P Q F W : Prop), W → (P ∧ Q) → (False ∨ F)) := by
  intro h
  have bad := h True True False True (by simp) (by simp)
  simpa using bad

theorem countermodel_T07 : ¬ (∀ (P Q F W : Prop), W → (P) → (P → Q) → (F)) := by
  intro h
  have bad := h True True False True (by simp) (by simp) (by simp)
  simpa using bad

theorem countermodel_T08 : ¬ (∀ (P Q F W : Prop), W → (P) → (P → Q) → (F ∧ True)) := by
  intro h
  have bad := h True True False True (by simp) (by simp) (by simp)
  simpa using bad

theorem countermodel_T09 : ¬ (∀ (P Q F W : Prop), W → (P) → (P → Q) → (False ∨ F)) := by
  intro h
  have bad := h True True False True (by simp) (by simp) (by simp)
  simpa using bad

theorem countermodel_T10 : ¬ (∀ (P Q R F W : Prop), W → (P) → (P → Q) → (Q → R) → (F)) := by
  intro h
  have bad := h True True True False True (by simp) (by simp) (by simp) (by simp)
  simpa using bad

theorem countermodel_T11 : ¬ (∀ (P Q R F W : Prop), W → (P) → (P → Q) → (Q → R) → (F ∧ True)) := by
  intro h
  have bad := h True True True False True (by simp) (by simp) (by simp) (by simp)
  simpa using bad

theorem countermodel_T12 : ¬ (∀ (P Q R F W : Prop), W → (P) → (P → Q) → (Q → R) → (False ∨ F)) := by
  intro h
  have bad := h True True True False True (by simp) (by simp) (by simp) (by simp)
  simpa using bad

theorem countermodel_T13 : ¬ (∀ (P Q F W : Prop), W → (P ∨ Q) → (F)) := by
  intro h
  have bad := h True True False True (by simp) (by simp)
  simpa using bad

theorem countermodel_T14 : ¬ (∀ (P Q F W : Prop), W → (P ∨ Q) → (F ∧ True)) := by
  intro h
  have bad := h True True False True (by simp) (by simp)
  simpa using bad

theorem countermodel_T15 : ¬ (∀ (P Q F W : Prop), W → (P ∨ Q) → (False ∨ F)) := by
  intro h
  have bad := h True True False True (by simp) (by simp)
  simpa using bad

theorem countermodel_T16 : ¬ (∀ (P Q F W : Prop), W → (P ∧ Q) → (F)) := by
  intro h
  have bad := h True True False True (by simp) (by simp)
  simpa using bad

theorem countermodel_T17 : ¬ (∀ (P Q F W : Prop), W → (P ∧ Q) → (F ∧ True)) := by
  intro h
  have bad := h True True False True (by simp) (by simp)
  simpa using bad

theorem countermodel_T18 : ¬ (∀ (P Q F W : Prop), W → (P ∧ Q) → (False ∨ F)) := by
  intro h
  have bad := h True True False True (by simp) (by simp)
  simpa using bad

theorem countermodel_T19 : ¬ (∀ (F W : Prop) (a b : Nat), W → (a = b) → (F)) := by
  intro h
  have bad := h False True 0 0 (by simp) (by simp)
  simpa using bad

theorem countermodel_T20 : ¬ (∀ (F W : Prop) (a b : Nat), W → (a = b) → (F ∧ True)) := by
  intro h
  have bad := h False True 0 0 (by simp) (by simp)
  simpa using bad

theorem countermodel_T21 : ¬ (∀ (F W : Prop) (a b : Nat), W → (a = b) → (False ∨ F)) := by
  intro h
  have bad := h False True 0 0 (by simp) (by simp)
  simpa using bad

theorem countermodel_T22 : ¬ (∀ (F W : Prop) (a b c : Nat), W → (a = b) → (b = c) → (F)) := by
  intro h
  have bad := h False True 0 0 0 (by simp) (by simp) (by simp)
  simpa using bad

theorem countermodel_T23 : ¬ (∀ (F W : Prop) (a b c : Nat), W → (a = b) → (b = c) → (F ∧ True)) := by
  intro h
  have bad := h False True 0 0 0 (by simp) (by simp) (by simp)
  simpa using bad

theorem countermodel_T24 : ¬ (∀ (F W : Prop) (a b c : Nat), W → (a = b) → (b = c) → (False ∨ F)) := by
  intro h
  have bad := h False True 0 0 0 (by simp) (by simp) (by simp)
  simpa using bad

theorem textbook_E01 (p q : Prop) : p ∧ q ↔ q ∧ p := by
  classical
  by_cases hp : p <;> by_cases hq : q <;> simp_all

theorem textbook_E02 (p q : Prop) : p ∨ q ↔ q ∨ p := by
  classical
  by_cases hp : p <;> by_cases hq : q <;> simp_all

theorem textbook_E03 (p q r : Prop) : (p ∧ q) ∧ r ↔ p ∧ (q ∧ r) := by
  classical
  by_cases hp : p <;> by_cases hq : q <;> by_cases hr : r <;> simp_all

theorem textbook_E04 (p q r : Prop) : (p ∨ q) ∨ r ↔ p ∨ (q ∨ r) := by
  classical
  by_cases hp : p <;> by_cases hq : q <;> by_cases hr : r <;> simp_all

theorem textbook_E05 (p q r : Prop) : p ∧ (q ∨ r) ↔ (p ∧ q) ∨ (p ∧ r) := by
  classical
  by_cases hp : p <;> by_cases hq : q <;> by_cases hr : r <;> simp_all

theorem textbook_E06 (p q r : Prop) : p ∨ (q ∧ r) ↔ (p ∨ q) ∧ (p ∨ r) := by
  classical
  by_cases hp : p <;> by_cases hq : q <;> by_cases hr : r <;> simp_all

theorem textbook_E07 (p q r : Prop) : (p → (q → r)) ↔ (p ∧ q → r) := by
  classical
  by_cases hp : p <;> by_cases hq : q <;> by_cases hr : r <;> simp_all

theorem textbook_E08 (p q r : Prop) : ((p ∨ q) → r) ↔ (p → r) ∧ (q → r) := by
  classical
  by_cases hp : p <;> by_cases hq : q <;> by_cases hr : r <;> simp_all

theorem textbook_E09 (p q : Prop) : ¬(p ∨ q) ↔ ¬p ∧ ¬q := by
  classical
  by_cases hp : p <;> by_cases hq : q <;> simp_all

theorem textbook_E10 (p q : Prop) : ¬p ∨ ¬q → ¬(p ∧ q) := by
  classical
  by_cases hp : p <;> by_cases hq : q <;> simp_all

theorem textbook_E11 (p : Prop) : ¬(p ∧ ¬p) := by
  classical
  by_cases hp : p <;> simp_all

theorem textbook_E12 (p q : Prop) : p ∧ ¬q → ¬(p → q) := by
  classical
  by_cases hp : p <;> by_cases hq : q <;> simp_all

theorem textbook_E13 (p q : Prop) : ¬p → (p → q) := by
  classical
  by_cases hp : p <;> by_cases hq : q <;> simp_all

theorem textbook_E14 (p q : Prop) : (¬p ∨ q) → (p → q) := by
  classical
  by_cases hp : p <;> by_cases hq : q <;> simp_all

theorem textbook_E15 (p : Prop) : p ∨ False ↔ p := by
  classical
  by_cases hp : p <;> simp_all

theorem textbook_E16 (p : Prop) : p ∧ False ↔ False := by
  classical
  by_cases hp : p <;> simp_all

theorem textbook_E17 (p q : Prop) : (p → q) → (¬q → ¬p) := by
  classical
  by_cases hp : p <;> by_cases hq : q <;> simp_all

theorem textbook_E18 (p q r : Prop) : (p → q ∨ r) → ((p → q) ∨ (p → r)) := by
  classical
  by_cases hp : p <;> by_cases hq : q <;> by_cases hr : r <;> simp_all

theorem textbook_E19 (p q : Prop) : ¬(p ∧ q) → ¬p ∨ ¬q := by
  classical
  by_cases hp : p <;> by_cases hq : q <;> simp_all

theorem textbook_E20 (p q : Prop) : ¬(p → q) → p ∧ ¬q := by
  classical
  by_cases hp : p <;> by_cases hq : q <;> simp_all

theorem textbook_E21 (p q : Prop) : (p → q) → (¬p ∨ q) := by
  classical
  by_cases hp : p <;> by_cases hq : q <;> simp_all

theorem textbook_E22 (p q : Prop) : (¬q → ¬p) → (p → q) := by
  classical
  by_cases hp : p <;> by_cases hq : q <;> simp_all

theorem textbook_E23 (p : Prop) : p ∨ ¬p := by
  classical
  by_cases hp : p <;> simp_all

theorem textbook_E24 (p q : Prop) : (((p → q) → p) → p) := by
  classical
  by_cases hp : p <;> by_cases hq : q <;> simp_all
