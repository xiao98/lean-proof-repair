import Lean
set_option autoImplicit false
set_option maxHeartbeats 150000

-- H01/dead_end
namespace TrialCase1
theorem Trial : ¬ (∀ (a b k : Nat), (a < b) → (b + k < a + k)) := by
  intro allBranches
  have noProof : ¬ (2 + 3 < 0 + 3) := by decide
  exact noProof (allBranches 0 2 3 (by decide))
#print axioms Trial
end TrialCase1

-- H01/reachable
namespace TrialCase2
theorem Trial (a b k : Nat) : (a < b) → ((a + k < b + k) ∨ (b + k < a + k)) := by
  intro h
  left
  omega
#print axioms Trial
end TrialCase2

-- H02/dead_end
namespace TrialCase3
theorem Trial : ¬ (∀ (xs ys zs : List Nat), (xs = ys) → ((xs ++ zs).reverse = ys.reverse ++ zs.reverse)) := by
  intro allBranches
  have noProof : ¬ ((([1] : List Nat) ++ [2]).reverse = ([1] : List Nat).reverse ++ ([2] : List Nat).reverse) := by decide
  exact noProof (allBranches [1] [1] [2] rfl)
#print axioms Trial
end TrialCase3

-- H02/reachable
namespace TrialCase4
theorem Trial (xs ys zs : List Nat) : (xs = ys) → (((xs ++ zs).reverse = ys.reverse ++ zs.reverse) ∨ ((xs ++ zs).reverse = zs.reverse ++ ys.reverse)) := by
  intro h
  right
  simp [h]
#print axioms Trial
end TrialCase4

-- H03/dead_end
namespace TrialCase5
theorem Trial : ¬ (∀ (f g : Nat → Nat) (a b : Nat), (a = b) → (f a = g b)) := by
  intro allBranches
  have noProof : ¬ ((3 : Nat) = 4) := by decide
  exact noProof (allBranches (fun x : Nat => x) (fun x : Nat => x + 1) 3 3 rfl)
#print axioms Trial
end TrialCase5

-- H03/reachable
namespace TrialCase6
theorem Trial (f g : Nat → Nat) (a b : Nat) : (a = b) → ((f a = g b) ∨ (f a = f b)) := by
  intro h
  right
  rw [h]
#print axioms Trial
end TrialCase6

-- H04/dead_end
namespace TrialCase7
theorem Trial : ¬ (∀ (f : Nat → Nat) (a b : Nat), (a = b) → (Option.map f (some a) = some b)) := by
  intro allBranches
  have noProof : ¬ ((some 3 : Option Nat) = some 2) := by decide
  exact noProof (allBranches (fun x : Nat => x + 1) 2 2 rfl)
#print axioms Trial
end TrialCase7

-- H04/reachable
namespace TrialCase8
theorem Trial (f : Nat → Nat) (a b : Nat) : (a = b) → ((Option.map f (some a) = some (f b)) ∨ (Option.map f (some a) = some b)) := by
  intro h
  left
  simp [h]
#print axioms Trial
end TrialCase8

-- H05/dead_end
namespace TrialCase9
theorem Trial : ¬ (∀ (b c : Bool), (b = !c) → ((!b) = (!c))) := by
  intro allBranches
  have noProof : ¬ ((!true) = (!false)) := by decide
  exact noProof (allBranches true false rfl)
#print axioms Trial
end TrialCase9

-- H05/reachable
namespace TrialCase10
theorem Trial (b c : Bool) : (b = !c) → (((!b) = c) ∨ ((!b) = (!c))) := by
  intro h
  left
  cases c <;> simp_all
#print axioms Trial
end TrialCase10

-- H06/dead_end
namespace TrialCase11
theorem Trial : ¬ (∀ (n : Nat), (0 < n) → (∃ k : Nat, n + k = 0)) := by
  intro allBranches
  rcases allBranches 1 (by decide) with ⟨k, hk⟩
  omega
#print axioms Trial
end TrialCase11

-- H06/reachable
namespace TrialCase12
theorem Trial (n : Nat) : (0 < n) → ((∃ k : Nat, n + k = 0) ∨ (∃ k : Nat, n = k + 1)) := by
  intro h
  right
  exact ⟨n - 1, by omega⟩
#print axioms Trial
end TrialCase12

-- H07/dead_end
namespace TrialCase13
theorem Trial : ¬ (∀ (x y : Nat), (x = y) → (y + 1 ∈ ([x] : List Nat))) := by
  intro allBranches
  have noProof : ¬ (3 ∈ ([2] : List Nat)) := by decide
  exact noProof (allBranches 2 2 rfl)
#print axioms Trial
end TrialCase13

-- H07/reachable
namespace TrialCase14
theorem Trial (x y : Nat) : (x = y) → ((y + 1 ∈ ([x] : List Nat)) ∨ (x ∈ ([y] : List Nat))) := by
  intro h
  right
  simp [h]
#print axioms Trial
end TrialCase14

-- H08/dead_end
namespace TrialCase15
theorem Trial : ¬ (∀ (u v : Nat × Nat), (u = v) → (u.swap.2 = v.2)) := by
  intro allBranches
  have noProof : ¬ ((1 : Nat) = 2) := by decide
  exact noProof (allBranches (1, 2) (1, 2) rfl)
#print axioms Trial
end TrialCase15

-- H08/reachable
namespace TrialCase16
theorem Trial (u v : Nat × Nat) : (u = v) → ((u.swap.1 = v.2) ∨ (u.swap.2 = v.2)) := by
  intro h
  left
  cases h
  rfl
#print axioms Trial
end TrialCase16

-- H09/dead_end
namespace TrialCase17
theorem Trial : ¬ (∀ (f : Nat → Nat) (xs ys : List Nat), (xs.length = ys.length) → (((xs.map f) ++ ys).length = ys.length)) := by
  intro allBranches
  have noProof : ¬ (([1, 1] : List Nat).length = ([1] : List Nat).length) := by decide
  exact noProof (allBranches (fun x : Nat => x) [1] [1] rfl)
#print axioms Trial
end TrialCase17

-- H09/reachable
namespace TrialCase18
theorem Trial (f : Nat → Nat) (xs ys : List Nat) : (xs.length = ys.length) → ((((xs.map f) ++ ys).length = ys.length) ∨ ((xs.map f).length = ys.length)) := by
  intro h
  right
  simpa using h
#print axioms Trial
end TrialCase18

-- H10/dead_end
namespace TrialCase19
theorem Trial : ¬ (∀ (P Q : Prop), (P → Q) → (¬ Q) → (P)) := by
  intro allBranches
  exact allBranches False False (fun t => t) (fun t => t)
#print axioms Trial
end TrialCase19

-- H10/reachable
namespace TrialCase20
theorem Trial (P Q : Prop) : (P → Q) → (¬ Q) → ((¬ P) ∨ (P)) := by
  intro h hn
  left
  exact fun hp => hn (h hp)
#print axioms Trial
end TrialCase20

-- H11/dead_end
namespace TrialCase21
theorem Trial : ¬ (∀ (n k : Nat), (0 < k) → (n % k = 0)) := by
  intro allBranches
  have noProof : ¬ ((5 : Nat) % 3 = 0) := by decide
  exact noProof (allBranches 5 3 (by decide))
#print axioms Trial
end TrialCase21

-- H11/reachable
namespace TrialCase22
theorem Trial (n k : Nat) : (0 < k) → ((n % k = 0) ∨ (n % k < k)) := by
  intro h
  right
  exact Nat.mod_lt n h
#print axioms Trial
end TrialCase22

-- H12/dead_end
namespace TrialCase23
theorem Trial : ¬ (∀ (u : Sum Nat Nat) (x : Nat), (u = Sum.inl x) → (u.elim (fun n => n + 1) id = x)) := by
  intro allBranches
  have noProof : ¬ ((3 : Nat) = 2) := by decide
  exact noProof (allBranches (Sum.inl 2) 2 rfl)
#print axioms Trial
end TrialCase23

-- H12/reachable
namespace TrialCase24
theorem Trial (u : Sum Nat Nat) (x : Nat) : (u = Sum.inl x) → ((u.elim id (fun n => n + 1) = x) ∨ (u.elim (fun n => n + 1) id = x)) := by
  intro h
  left
  simp [h, Sum.elim]
#print axioms Trial
end TrialCase24
