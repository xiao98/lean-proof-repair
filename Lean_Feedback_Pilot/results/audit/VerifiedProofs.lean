import Lean
set_option autoImplicit false
set_option maxHeartbeats 150000

theorem proof_042c75b06fec0764 (P Q F W : Prop) (junk : W) : (P ∧ Q) → ((F) ∨ (Q ∧ P)) := by
  intro h
  right
  exact ⟨h.2, h.1⟩
#print axioms proof_042c75b06fec0764

theorem proof_047c155784ac82fa (F W : Prop) (a b : Nat) (junk : W) : (a = b) → ((b = a) ∨ (False ∨ F)) := by
  intro h
  left
  exact h.symm
#print axioms proof_047c155784ac82fa

theorem proof_048cee8e450d7e58 (P Q F W : Prop) (junk : W) : (P ∧ Q) → ((F) ∨ (Q)) := by
  intro h
  cases h with
  | intro hP hQ =>
    right
    exact hQ
#print axioms proof_048cee8e450d7e58

theorem proof_04a120da820640d9 (F W : Prop) (a b : Nat) (junk : W) : (a = b) → ((b = a) ∨ (False ∨ F)) := by
  intro h_eq
  simp [h_eq]
#print axioms proof_04a120da820640d9

theorem proof_062eb1f7beccb52d (P Q F W : Prop) (junk : W) : (P ∨ Q) → ((Q ∨ P) ∨ (False ∨ F)) := by
  intro h
  cases h with
  | inl hpq =>
    simp [hpq]
  | inr hq =>
    simp [hq]
#print axioms proof_062eb1f7beccb52d

theorem proof_0e1d89766a3ff80a (P Q F W : Prop) (junk : W) : (P ∧ Q) → ((False ∨ F) ∨ (Q ∧ P)) := by
  intro h
  right
  exact ⟨h.2, h.1⟩
#print axioms proof_0e1d89766a3ff80a

theorem proof_2106a4791184d6e2 (P Q F W : Prop) (junk : W) : (P ∧ Q) → ((Q) ∨ (F ∧ True)) := by
  intro h
  left
  rcases h with ⟨p, q⟩
  exact q
#print axioms proof_2106a4791184d6e2

theorem proof_269ac92c131e6637 (F W : Prop) (a b c : Nat) (junk : W) : (a = b) → (b = c) → ((False ∨ F) ∨ (a = c)) := by
  intro h₁ h₂
  have h3 : a = c := by
    rw [h₁, h₂]
  simp [h3]
#print axioms proof_269ac92c131e6637

theorem proof_291c3d53873bc7fa (P Q F W : Prop) (junk : W) : (P ∧ Q) → ((Q ∧ P) ∨ (F ∧ True)) := by
  intro h
  rcases h with ⟨p, q⟩
  left
  constructor
  · exact q
  · exact p
#print axioms proof_291c3d53873bc7fa

theorem proof_2bf21d49ab9b00dc (F W : Prop) (a b : Nat) (junk : W) : (a = b) → ((F ∧ True) ∨ (b = a)) := by
  intro h_eq
  simp [h_eq]
#print axioms proof_2bf21d49ab9b00dc

theorem proof_2ccdc32453d83792 (F W : Prop) (a b : Nat) (junk : W) : (a = b) → ((b = a) ∨ (F)) := by
  intro h
  have h1 : b = a := by
    exact h.symm
  left
  exact h1
#print axioms proof_2ccdc32453d83792

theorem proof_30e71af99383ed4d (p q : Prop) : p ∧ q ↔ q ∧ p := by
  constructor
  · -- Assume p ∧ q, we need to prove q ∧ p
    intro h
    rcases h with ⟨hp, hq⟩
    exact ⟨hq, hp⟩
  · -- Assume q ∧ p, we need to prove p ∧ q
    intro h
    rcases h with ⟨hq, hp⟩
    exact ⟨hp, hq⟩
#print axioms proof_30e71af99383ed4d

theorem proof_31b81d4f1a5878e5 (p q : Prop) : p ∧ ¬q → ¬(p → q) := by
  intro h
  have h1 : p := h.1
  have h2 : ¬q := h.2
  intro h3
  have h4 : p → q := h3
  have h5 : q := h4 h1
  contradiction
#print axioms proof_31b81d4f1a5878e5

theorem proof_39e51d4e13cba282 (P Q F W : Prop) (junk : W) : (P ∧ Q) → ((Q) ∨ (F ∧ True)) := by
  intro h
  left
  exact h.2
#print axioms proof_39e51d4e13cba282

theorem proof_3a0f9d988b73accd (F W : Prop) (a b c : Nat) (junk : W) : (a = b) → (b = c) → ((False ∨ F) ∨ (a = c)) := by
  intro h₁ h₂
  right
  exact h₁.trans h₂
#print axioms proof_3a0f9d988b73accd

theorem proof_3ce5f4e6b8cc83ef (F W : Prop) (a b c : Nat) (junk : W) : (a = b) → (b = c) → ((a = c) ∨ (F ∧ True)) := by
  intro h₁ h₂
  simp [h₁, h₂]
#print axioms proof_3ce5f4e6b8cc83ef

theorem proof_42debe455388c924 (P Q F W : Prop) (junk : W) : (P ∨ Q) → ((Q ∨ P) ∨ (F)) := by
  intro h
  cases h with
  | inl hpq =>
    simp [hpq]
  | inr hqp =>
    simp [hqp]
#print axioms proof_42debe455388c924

theorem proof_454a6f4b38c1414f (F W : Prop) (a b : Nat) (junk : W) : (a = b) → ((b = a) ∨ (F)) := by
  intro h
  left
  rw [eq_comm] at h
  exact h
#print axioms proof_454a6f4b38c1414f

theorem proof_471b455075ac8b2a (P Q F W : Prop) (junk : W) : (P) → (P → Q) → ((Q) ∨ (F)) := by
  intro hp f
  left
  apply f
  exact hp
#print axioms proof_471b455075ac8b2a

theorem proof_476ac54b41a3ee8f (P Q F W : Prop) (junk : W) : (P ∧ Q) → ((Q) ∨ (F ∧ True)) := by
  intro h
  rcases h with ⟨hp, hq⟩
  left
  exact hq
#print axioms proof_476ac54b41a3ee8f

theorem proof_4a0e1a5e04e52490 (P Q F W : Prop) (junk : W) : (P) → (Q) → ((P ∧ Q) ∨ (False ∨ F)) := by
  intro P' Q'
  left
  exact ⟨P', Q'⟩
#print axioms proof_4a0e1a5e04e52490

theorem proof_4a3dd853c8d5592e (F W : Prop) (a b : Nat) (junk : W) : (a = b) → ((b = a) ∨ (F)) := by
  intro h
  left
  exact h.symm
#print axioms proof_4a3dd853c8d5592e

theorem proof_5b434aa9734255ad (F W : Prop) (a b : Nat) (junk : W) : (a = b) → ((F ∧ True) ∨ (b = a)) := by
  intro h
  simp [h]
#print axioms proof_5b434aa9734255ad

theorem proof_5bc7b8a113ca7590 (p q : Prop) : ¬p → (p → q) := by
  intro hp
  intro hp2
  contradiction
#print axioms proof_5bc7b8a113ca7590

theorem proof_63bc42faf198bbb6 (P Q F W : Prop) (junk : W) : (P ∧ Q) → ((False ∨ F) ∨ (Q)) := by
  intro h
  rcases h with ⟨hp, hq⟩
  right
  exact hq
#print axioms proof_63bc42faf198bbb6

theorem proof_651c521f31b63c62 (P Q F W : Prop) (junk : W) : (P) → (P → Q) → ((Q) ∨ (F)) := by
  intro hp f
  left
  exact f hp
#print axioms proof_651c521f31b63c62

theorem proof_67b2a4ff1f01ee92 (P Q F W : Prop) (junk : W) : (P ∧ Q) → ((Q) ∨ (F ∧ True)) := by
  intro h
  left
  rcases h with ⟨hp, hq⟩
  exact hq
#print axioms proof_67b2a4ff1f01ee92

theorem proof_6c02cb93609393d6 (P Q F W : Prop) (junk : W) : (P) → (P → Q) → ((Q) ∨ (False ∨ F)) := by
  intro hp f
  left
  exact f hp
#print axioms proof_6c02cb93609393d6

theorem proof_6fac6638d4e2a5ac (F W : Prop) (a b c : Nat) (junk : W) : (a = b) → (b = c) → ((a = c) ∨ (F ∧ True)) := by
  intro h₁ h₂
  have h3 : a = c := by
    rw [h₁, h₂]
  left
  exact h3
#print axioms proof_6fac6638d4e2a5ac

theorem proof_709283e9a390242e (P Q F W : Prop) (junk : W) : (P ∧ Q) → ((F) ∨ (Q)) := by
  intro h
  rcases h with ⟨hp, hq⟩
  right
  exact hq
#print axioms proof_709283e9a390242e

theorem proof_71476d97019d04b7 (F W : Prop) (a b : Nat) (junk : W) : (a = b) → ((F ∧ True) ∨ (b = a)) := by
  intro h
  right
  exact h.symm
#print axioms proof_71476d97019d04b7

theorem proof_7275a68a9edebbe6 (P Q F W : Prop) (junk : W) : (P) → (Q) → ((P ∧ Q) ∨ (F)) := by
  intro hp hq
  left
  constructor
  · exact hp
  · exact hq
#print axioms proof_7275a68a9edebbe6

theorem proof_73e6233045d82097 (P Q F W : Prop) (junk : W) : (P ∧ Q) → ((F) ∨ (Q)) := by
  intro h
  right
  exact h.2
#print axioms proof_73e6233045d82097

theorem proof_7f1ad12c084f4d2a (p q : Prop) : p ∧ ¬q → ¬(p → q) := by
  intro h
  have hp : p := h.1
  have hq : ¬q := h.2
  have h1 : ¬(p → q) := by
    intro h2
    have hp' : p := hp
    have hq' : ¬q := hq
    have h3 : p → q := h2
    have h4 : p := hp'
    have h5 : q := h3 h4
    have h6 : ¬q := hq'
    contradiction
  exact h1
#print axioms proof_7f1ad12c084f4d2a

theorem proof_805a681ce42b0cfd (P Q F W : Prop) (junk : W) : (P ∨ Q) → ((F ∧ True) ∨ (Q ∨ P)) := by
  intro h
  cases h with
  | inl hp =>
    simp [hp]
  | inr hq =>
    simp [hq]
#print axioms proof_805a681ce42b0cfd

theorem proof_85321a739beaf6aa (P Q F W : Prop) (junk : W) : (P ∧ Q) → ((False ∨ F) ∨ (Q)) := by
  intro h
  right
  exact h.2
#print axioms proof_85321a739beaf6aa

theorem proof_8a00a2c784f208ae (F W : Prop) (a b : Nat) (junk : W) : (a = b) → ((F ∧ True) ∨ (b = a)) := by
  intro h_eq
  simp [h_eq]
  <;> omega
#print axioms proof_8a00a2c784f208ae

theorem proof_8a43d2948b03c04a (P Q F W : Prop) (junk : W) : (P) → (P → Q) → ((F ∧ True) ∨ (Q)) := by
  intro hp f
  right
  exact f hp
#print axioms proof_8a43d2948b03c04a

theorem proof_8e85f3690cd108ca (F W : Prop) (a b c : Nat) (junk : W) : (a = b) → (b = c) → ((False ∨ F) ∨ (a = c)) := by
  intro h₁ h₂
  have h3 : a = c := by
    rw [h₁, h₂]
  right
  exact h3
#print axioms proof_8e85f3690cd108ca

theorem proof_945662bd1c16e14f (P Q F W : Prop) (junk : W) : (P) → (P → Q) → ((Q) ∨ (False ∨ F)) := by
  intro hp f
  left
  apply f
  exact hp
#print axioms proof_945662bd1c16e14f

theorem proof_9477da7a071304aa (P Q F W : Prop) (junk : W) : (P ∧ Q) → ((False ∨ F) ∨ (Q ∧ P)) := by
  intro h
  cases h with
  | intro hP hQ =>
    right
    exact ⟨hQ, hP⟩
#print axioms proof_9477da7a071304aa

theorem proof_988cfe25a223b458 (P Q F W : Prop) (junk : W) : (P ∧ Q) → ((Q) ∨ (F ∧ True)) := by
  intro h
  left
  simp [h.2]
#print axioms proof_988cfe25a223b458

theorem proof_a7bb0b6045769688 (P Q F W : Prop) (junk : W) : (P ∧ Q) → ((Q ∧ P) ∨ (F ∧ True)) := by
  intro h
  rcases h with ⟨hP, hQ⟩
  left
  exact ⟨hQ, hP⟩
#print axioms proof_a7bb0b6045769688

theorem proof_acfeea2101af3c2f (P Q F W : Prop) (junk : W) : (P) → (Q) → ((P ∧ Q) ∨ (F)) := by
  intro hp hq
  left
  exact ⟨hp, hq⟩
#print axioms proof_acfeea2101af3c2f

theorem proof_b4a8f6f4504c7906 (P Q F W : Prop) (junk : W) : (P ∨ Q) → ((Q ∨ P) ∨ (F)) := by
  intro h
  cases h with
  | inl hp =>
    simp [hp]
  | inr hq =>
    simp [hq]
#print axioms proof_b4a8f6f4504c7906

theorem proof_c4c091f57ee0f60f (F W : Prop) (a b c : Nat) (junk : W) : (a = b) → (b = c) → ((F) ∨ (a = c)) := by
  intro h₁ h₂
  right
  exact h₁.trans h₂
#print axioms proof_c4c091f57ee0f60f

theorem proof_c8ffe87f6f2dda77 (p q : Prop) : p ∧ q ↔ q ∧ p := by
  constructor
  · -- Assume p ∧ q, prove q ∧ p
    intro h
    cases h with
    | intro hp hq =>
      constructor
      · exact hq
      · exact hp
  · -- Assume q ∧ p, prove p ∧ q
    intro h
    cases h with
    | intro hq hp =>
      constructor
      · exact hp
      · exact hq
#print axioms proof_c8ffe87f6f2dda77

theorem proof_ca01a60bc2335004 (F W : Prop) (a b : Nat) (junk : W) : (a = b) → ((b = a) ∨ (F)) := by
  intro h
  left
  rw [h]
#print axioms proof_ca01a60bc2335004

theorem proof_d24fa3366178f094 (P Q F W : Prop) (junk : W) : (P ∧ Q) → ((Q) ∨ (F ∧ True)) := by
  intro h
  rcases h with ⟨p, q⟩
  left
  exact q
#print axioms proof_d24fa3366178f094

theorem proof_d528957d6f9d16fb (P Q F W : Prop) (junk : W) : (P ∧ Q) → ((Q ∧ P) ∨ (F ∧ True)) := by
  intro h
  rcases h with ⟨hP, hQ⟩
  left
  constructor
  · exact hQ
  · exact hP
#print axioms proof_d528957d6f9d16fb

theorem proof_d6d5205aa20119a6 (P Q F W : Prop) (junk : W) : (P ∨ Q) → ((Q ∨ P) ∨ (F)) := by
  intro h
  cases h with
  | inl hpq =>
    simp [hpq]
  | inr hqP =>
    simp [hqP]
#print axioms proof_d6d5205aa20119a6

theorem proof_d788df3484c5faf1 (P Q F W : Prop) (junk : W) : (P) → (Q) → ((P ∧ Q) ∨ (False ∨ F)) := by
  intro hp hq
  left
  exact ⟨hp, hq⟩
#print axioms proof_d788df3484c5faf1

theorem proof_d7b77a5771b5cdee (p q : Prop) : p ∧ q ↔ q ∧ p := by
  constructor
  · -- Assume p ∧ q, need to prove q ∧ p
    intro h
    cases h with
    | intro hp hq =>
      constructor
      · exact hq
      · exact hp
  · -- Assume q ∧ p, need to prove p ∧ q
    intro h
    cases h with
    | intro hq hp =>
      constructor
      · exact hp
      · exact hq
#print axioms proof_d7b77a5771b5cdee

theorem proof_eef91fb03844d6ed (F W : Prop) (a b : Nat) (junk : W) : (a = b) → ((b = a) ∨ (False ∨ F)) := by
  intro h
  simp [h]
#print axioms proof_eef91fb03844d6ed

theorem proof_f7cc7ae71517d98c (P Q F W : Prop) (junk : W) : (P ∧ Q) → ((Q ∧ P) ∨ (F ∧ True)) := by
  intro h
  rcases h with ⟨hp, hq⟩
  left
  constructor
  · exact hq
  · exact hp
#print axioms proof_f7cc7ae71517d98c

theorem proof_f8c1eb546c9c4f6c (F W : Prop) (a b c : Nat) (junk : W) : (a = b) → (b = c) → ((a = c) ∨ (F ∧ True)) := by
  intro h1 h2
  have h3 : a = c := by
    omega
  left
  exact h3
#print axioms proof_f8c1eb546c9c4f6c

theorem proof_fc982a0659416846 (F W : Prop) (a b : Nat) (junk : W) : (a = b) → ((F ∧ True) ∨ (b = a)) := by
  intro h_eq
  simp at h_eq ⊢
  all_goals omega
#print axioms proof_fc982a0659416846

theorem proof_fd441e6d7d4f0134 (P Q F W : Prop) (junk : W) : (P) → (Q) → ((F ∧ True) ∨ (P ∧ Q)) := by
  intro hp hq
  right
  exact ⟨hp, hq⟩
#print axioms proof_fd441e6d7d4f0134

