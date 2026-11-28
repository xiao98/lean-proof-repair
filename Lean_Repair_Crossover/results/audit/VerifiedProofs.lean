import Lean
set_option autoImplicit false
set_option maxHeartbeats 150000

-- 029eaf662d6a6016806ec538096a9dded6260e0b2fa665f566d2bc00c655564b
namespace TrialCase1
theorem Trial (f : Nat → Nat) (a b : Nat) : (a = b) → ((Option.map f (some a) = some (f b)) ∨ (Option.map f (some a) = some b)) := by
  intro h
  rw [h]




  simp
#print axioms Trial
end TrialCase1

-- 03fc2b8762576eaf0ad03e04ab255707142f51bfe0f5277c97abbc1dfd6e99f7
namespace TrialCase2
theorem Trial (p q : Prop) : p ∧ q ↔ q ∧ p := by
  constructor
  intro h
  exact ⟨h.2, h.1⟩
  intro h






  exact ⟨h.2, h.1⟩
#print axioms Trial
end TrialCase2

-- 0608605cf661c4a52a9b55e95ee249354d9e7eaa4a82f21b38a2da78b1e36afb
namespace TrialCase3
theorem Trial (p q : Prop) : p ∨ q ↔ q ∨ p := by
  rw [or_comm]
#print axioms Trial
end TrialCase3

-- 1173737b92a29ebb14f49f8704200e0a11f4a95ee309b101b5e18ed5a1ba9769
namespace TrialCase4
theorem Trial (u : Sum Nat Nat) (x : Nat) : (u = Sum.inl x) → ((u.elim id (fun n => n + 1) = x) ∨ (u.elim (fun n => n + 1) id = x)) := by
  intro h





  rw [h]




  simp
#print axioms Trial
end TrialCase4

-- 1a8b3b120865723739c0e3b53d651689f429f1b6c9c40a3f6569ee156bbfb1cf
namespace TrialCase5
theorem Trial (P Q : Prop) : (P → Q) → (¬ Q) → ((¬ P) ∨ (P)) := by
  intro h1 h2






  by_cases h3 : P <;> simp_all
#print axioms Trial
end TrialCase5

-- 1d6077fc4c0f977cf180e5f4dc9ac30599f07e10b71ba001cf30ab1056101b12
namespace TrialCase6
theorem Trial (n k : Nat) : (0 < k) → ((n % k = 0) ∨ (n % k < k)) := by
  intro h





  exact Or.inr (Nat.mod_lt n h)
#print axioms Trial
end TrialCase6

-- 24d732714ae042ab4819734c14cf08491c4a1fba13e0092d733784a2207265fa
namespace TrialCase7
theorem Trial (f : Nat → Nat) (xs ys : List Nat) : (xs.length = ys.length) → ((((xs.map f) ++ ys).length = ys.length) ∨ ((xs.map f).length = ys.length)) := by
  intro h
  rw [List.length_append]




  simp [h]
#print axioms Trial
end TrialCase7

-- 2b8ee4d35e2159edb21d419973e469cae724e302294670009695470ee2399342
namespace TrialCase8
theorem Trial (P Q : Prop) : (P → Q) → (¬ Q) → ((¬ P) ∨ (P)) := by
  intro h hn
  left
  exact mt h hn
#print axioms Trial
end TrialCase8

-- 2c06165b46d629a70e1cbe84770640adecf92c4b9921a2c2b10595212a2f2273
namespace TrialCase9
theorem Trial (b c : Bool) : (b = !c) → (((!b) = c) ∨ ((!b) = (!c))) := by
  intro h





  simp [h]
#print axioms Trial
end TrialCase9

-- 2e678e7a90d74dd4a873ab717e8cdf0e86198066af452f5cdea958ea4ff219a9
namespace TrialCase10
theorem Trial (p q : Prop) : p ∧ ¬q → ¬(p → q) := by
  intro h





  intro h2





  have h3 : q := by




    apply h2




    exact h.1





  exact h.2 h3
#print axioms Trial
end TrialCase10

-- 35b650903f79ebfab94d5e4a6c2c73db04d314a8e3a457f2162782e0dc52ef14
namespace TrialCase11
theorem Trial (a b k : Nat) : (a < b) → ((a + k < b + k) ∨ (b + k < a + k)) := by
  intro h





  have h1 : a + k < b + k := by




    omega





  exact Or.inl h1
#print axioms Trial
end TrialCase11

-- 3dec815d4c1982dc130389667432c29e00db0e45d110113957a089362df592b0
namespace TrialCase12
theorem Trial (a b k : Nat) : (a < b) → ((a + k < b + k) ∨ (b + k < a + k)) := by
  intro h
  left





  omega
#print axioms Trial
end TrialCase12

-- 49d17a256f9a91fb1a2835890e3de8a970c291c88be3817088487794e85f28d4
namespace TrialCase13
theorem Trial (f : Nat → Nat) (a b : Nat) : (a = b) → ((Option.map f (some a) = some (f b)) ∨ (Option.map f (some a) = some b)) := by
  intro h
  subst h




  simp
#print axioms Trial
end TrialCase13

-- 4d9b4b05012d497eb6007de85cc9afc68433284273f9823531f8ea03fe4d3e96
namespace TrialCase14
theorem Trial (p q : Prop) : p ∧ ¬q → ¬(p → q) := by
  intro h
  have hp : p := h.1
  have hnq : ¬q := h.2





  intro hq





  have hq' : q := hq hp





  exact hnq hq'
#print axioms Trial
end TrialCase14

-- 4db6843d6b367f29c3ae89cb976d47dcbfc456fe69c45652410888d0cf8592dd
namespace TrialCase15
theorem Trial (p q : Prop) : (p → q) → (¬p ∨ q) := by
  intro h





  by_cases hp : p






  · right





    exact h hp






  · left





    exact hp
#print axioms Trial
end TrialCase15

-- 548cd5fbfa48dec4f66c3c618ab3460e071f10065b64d386e2612c71c766ed39
namespace TrialCase16
theorem Trial (p q : Prop) : p ∧ ¬q → ¬(p → q) := by
  intro h





  intro h1





  have h2 : q := by




    apply h1




    exact h.1





  exact h.2 h2
#print axioms Trial
end TrialCase16

-- 588e8a616cbea151d23d367e5e7f44ccd3dfeb7dbb5f8782c8168b42cee2d142
namespace TrialCase17
theorem Trial (p q : Prop) : (p → q) → (¬p ∨ q) := by
  intro h
  by_cases hp : p <;> simp_all
#print axioms Trial
end TrialCase17

-- 5b98bf20af8925151fd84660099a60cb410e510da1e600020c8268044059fdd2
namespace TrialCase18
theorem Trial (n k : Nat) : (0 < k) → ((n % k = 0) ∨ (n % k < k)) := by
  intro h
  right
  exact Nat.mod_lt n h
#print axioms Trial
end TrialCase18

-- 669999c5d1f9886d1b04857aee6db34f88279df2855673c5e8f939739fb85a78
namespace TrialCase19
theorem Trial (f g : Nat → Nat) (a b : Nat) : (a = b) → ((f a = g b) ∨ (f a = f b)) := by
  intro h
  right
  rw [h]
#print axioms Trial
end TrialCase19

-- 6956bdda2fca91b99fc498dc78bde293a331b43e0a9e32efa550ce03f07e9f6c
namespace TrialCase20
theorem Trial (p q : Prop) : (p → q) → (¬q → ¬p) := by
  intro hp
  intro hnq





  intro hp'





  apply hnq




  exact hp hp'
#print axioms Trial
end TrialCase20

-- 738d9a1d77676a9d8ec6b798302cffec9debf8cc307a6d977100616a1c4b932f
namespace TrialCase21
theorem Trial (a b k : Nat) : (a < b) → ((a + k < b + k) ∨ (b + k < a + k)) := by
  intro h
  left
  omega
#print axioms Trial
end TrialCase21

-- 79a7a9a7eac35d67178aa773b8cf3b8aebfd3bbb9ce113f679d9bfb632122b1f
namespace TrialCase22
theorem Trial (x y : Nat) : (x = y) → ((y + 1 ∈ ([x] : List Nat)) ∨ (x ∈ ([y] : List Nat))) := by
  intro h





  subst h




  simp
#print axioms Trial
end TrialCase22

-- 85affbf5537a4a1ee1602e3d2aee7edb9e914fca64cfaef7a97303a6cd6e9da7
namespace TrialCase23
theorem Trial (f : Nat → Nat) (xs ys : List Nat) : (xs.length = ys.length) → ((((xs.map f) ++ ys).length = ys.length) ∨ ((xs.map f).length = ys.length)) := by
  intro h
  simp [h, List.length_append, List.length_map]
#print axioms Trial
end TrialCase23

-- 875c234dc6c70d02fe8d9fddb362e6cd0c09c486374ef44b61ce81c79f882581
namespace TrialCase24
theorem Trial (u v : Nat × Nat) : (u = v) → ((u.swap.1 = v.2) ∨ (u.swap.2 = v.2)) := by
  intro h
  rw [h]




  simp
#print axioms Trial
end TrialCase24

-- 89da3670d4059e4c3012a473015b97dd797bf66ed0971bbd8341ccfd3d71470e
namespace TrialCase25
theorem Trial (a b k : Nat) : (a < b) → ((a + k < b + k) ∨ (b + k < a + k)) := by
  intro h
  left





  exact Nat.add_lt_add_right h k
#print axioms Trial
end TrialCase25

-- 929af53717478c3a0e97949fc8a943b637a1eb71ca178b15c047e66e5dcce333
namespace TrialCase26
theorem Trial (x y : Nat) : (x = y) → ((y + 1 ∈ ([x] : List Nat)) ∨ (x ∈ ([y] : List Nat))) := by
  intro h
  subst x





  simp
#print axioms Trial
end TrialCase26

-- 9b44f43af187c7204c61ae1e44efc8480389857c8b9cd0109faf6ea438b45318
namespace TrialCase27
theorem Trial (u v : Nat × Nat) : (u = v) → ((u.swap.1 = v.2) ∨ (u.swap.2 = v.2)) := by
  intro h





  rw [h]




  simp
#print axioms Trial
end TrialCase27

-- 9c839160e611925a05336b09bd9bb12142db21faa2a12c9383a097beddb5641e
namespace TrialCase28
theorem Trial (n : Nat) : (0 < n) → ((∃ k : Nat, n + k = 0) ∨ (∃ k : Nat, n = k + 1)) := by
  intro h
  apply Or.inr





  exact ⟨n - 1, by omega⟩
#print axioms Trial
end TrialCase28

-- a061d3534ec8f88e64476b4842ecb2f4ba7c4a319409d0106c5e2d6e52f5a8fd
namespace TrialCase29
theorem Trial (P Q : Prop) : (P → Q) → (¬ Q) → ((¬ P) ∨ (P)) := by
  intro h hn
  by_cases hP : P <;> simp_all
#print axioms Trial
end TrialCase29

-- a19b016c3dec3e21368c48133f84ea5f8f17a7026cd96aec8fac6b37f9889887
namespace TrialCase30
theorem Trial (f g : Nat → Nat) (a b : Nat) : (a = b) → ((f a = g b) ∨ (f a = f b)) := by
  intro h





  subst h




  simp
#print axioms Trial
end TrialCase30

-- a76c4ed7234c4ea75d679ea42fd6be4f43e45f82fcc2ad4028daef719bc38075
namespace TrialCase31
theorem Trial (a b k : Nat) : (a < b) → ((a + k < b + k) ∨ (b + k < a + k)) := by
  intro h
  left
  exact Nat.add_lt_add_right h k
#print axioms Trial
end TrialCase31

-- a983f42543a927b996752ab174e49c18384627750c33b65befa4059994fe3e4c
namespace TrialCase32
theorem Trial (p q : Prop) : (¬p ∨ q) → (p → q) := by
  intro h





  cases h with






  | inl hnp => intro hp; contradiction






  | inr hq => intro hp; exact hq
#print axioms Trial
end TrialCase32

-- ad57dcdc01753fae3a84228db57ba3c5303349676bd511f3d973b6995aa46c71
namespace TrialCase33
theorem Trial (xs ys zs : List Nat) : (xs = ys) → (((xs ++ zs).reverse = ys.reverse ++ zs.reverse) ∨ ((xs ++ zs).reverse = zs.reverse ++ ys.reverse)) := by
  intro h





  have h1 : xs = ys := h





  rw [h1]




  simp
#print axioms Trial
end TrialCase33

-- af4682c7128296044682dfaa4d415b62bd2199e384e4130266e5d26494a65e76
namespace TrialCase34
theorem Trial (xs ys zs : List Nat) : (xs = ys) → (((xs ++ zs).reverse = ys.reverse ++ zs.reverse) ∨ ((xs ++ zs).reverse = zs.reverse ++ ys.reverse)) := by
  intro h





  rw [h]




  simp
#print axioms Trial
end TrialCase34

-- b2c5e352074a3d06e94abd8443bcd97bd85b342da154e534c1ef26c46455394b
namespace TrialCase35
theorem Trial (f g : Nat → Nat) (a b : Nat) : (a = b) → ((f a = g b) ∨ (f a = f b)) := by
  intro h
  subst h




  simp
#print axioms Trial
end TrialCase35

-- b4b02bc618dcb44d52515ea319fef19e28a346c8a4f6c52e3c82bb960e77a315
namespace TrialCase36
theorem Trial (xs ys zs : List Nat) : (xs = ys) → (((xs ++ zs).reverse = ys.reverse ++ zs.reverse) ∨ ((xs ++ zs).reverse = zs.reverse ++ ys.reverse)) := by
  intro h
  right
  rw [h]





  simp [List.reverse_append, List.append_assoc]
#print axioms Trial
end TrialCase36

-- b6fcd33e3a06ddbcf0ede159b4af3a9c2f022adcff6a8e4a23fc12f5bcda8374
namespace TrialCase37
theorem Trial (p q : Prop) : p ∧ ¬q → ¬(p → q) := by
  intro h
  have hp : p := h.1
  have hq : ¬q := h.2
  have hnpq : ¬(p → q) := by




    intro h'





    have hq' : q := h' hp





    exact hq hq'





  exact hnpq
#print axioms Trial
end TrialCase37

-- bce59784a25ba750a8e4c7cd772eb74038de2e07f5f737115ef70fa279355b33
namespace TrialCase38
theorem Trial (p q : Prop) : (p → q) → (¬q → ¬p) := by
  intro hp
  exact fun hq => mt hp hq
#print axioms Trial
end TrialCase38

-- bde2c69f9d9250b4145b989dfd70832d51ddff9248e027ff379013a90256d7c0
namespace TrialCase39
theorem Trial (x y : Nat) : (x = y) → ((y + 1 ∈ ([x] : List Nat)) ∨ (x ∈ ([y] : List Nat))) := by
  intro h
  rw [h]




  simp
#print axioms Trial
end TrialCase39

-- c702fa533a23db9418ebc12c9d5154e5e3e0719292f0a2a4edfd7fc3a263d765
namespace TrialCase40
theorem Trial (x y : Nat) : (x = y) → ((y + 1 ∈ ([x] : List Nat)) ∨ (x ∈ ([y] : List Nat))) := by
  intro h





  rw [h]




  simp
#print axioms Trial
end TrialCase40

-- cd10d1fb901d30b6c930f53a97f44a29900c6e92c52e72e30702f7833d37ae20
namespace TrialCase41
theorem Trial (p : Prop) : p ∧ False ↔ False := by
  constructor <;> intro h <;> simp_all
#print axioms Trial
end TrialCase41

-- d1a4cafbd4b14173b62bba30c423d1051d2bd74fcaaf1555e63ce7dc3539fc8c
namespace TrialCase42
theorem Trial (n k : Nat) : (0 < k) → ((n % k = 0) ∨ (n % k < k)) := by
  intro h
  exact Or.inr (Nat.mod_lt n h)
#print axioms Trial
end TrialCase42

-- d28182bfc3dde68fd37cbb07301ce1531c5917b21ec288f564da707712af4153
namespace TrialCase43
theorem Trial (b c : Bool) : (b = !c) → (((!b) = c) ∨ ((!b) = (!c))) := by
  intro h





  cases b <;> cases c <;> simp_all
#print axioms Trial
end TrialCase43

-- d30218dc88dd67130263df8523dc0618359e71658e407f6e4e9006c45820e7a8
namespace TrialCase44
theorem Trial (p q : Prop) : p ∧ q ↔ q ∧ p := by
  constructor <;> intro h <;> simp_all [and_comm]
#print axioms Trial
end TrialCase44

-- d6a3fd922213488be51dc35fee6231d03d380b884484d4603eaa07e22c2063bc
namespace TrialCase45
theorem Trial (xs ys zs : List Nat) : (xs = ys) → (((xs ++ zs).reverse = ys.reverse ++ zs.reverse) ∨ ((xs ++ zs).reverse = zs.reverse ++ ys.reverse)) := by
  intro h
  right
  rw [h]





  simp [List.reverse_append, List.reverse_append]
#print axioms Trial
end TrialCase45

-- d7505943b9ba572775418cf959db8641306ad88a6713c8f49348376a1024af57
namespace TrialCase46
theorem Trial (f : Nat → Nat) (a b : Nat) : (a = b) → ((Option.map f (some a) = some (f b)) ∨ (Option.map f (some a) = some b)) := by
  intro h





  rw [h]




  simp
#print axioms Trial
end TrialCase46

-- e1cb8f3b862218571ecfe76d00076bd1a570f8f169b92e530ceab0ae67a67147
namespace TrialCase47
theorem Trial (b c : Bool) : (b = !c) → (((!b) = c) ∨ ((!b) = (!c))) := by
  intro h
  cases c <;> simp [h]
#print axioms Trial
end TrialCase47

-- ea51540b7f2960e0025b07bf7527fb134e42f03521ba25edc636636e41e6b8b8
namespace TrialCase48
theorem Trial (n : Nat) : (0 < n) → ((∃ k : Nat, n + k = 0) ∨ (∃ k : Nat, n = k + 1)) := by
  intro h
  right





  exact ⟨n - 1, by omega⟩
#print axioms Trial
end TrialCase48

-- f19f2729753b5e20ae47b115b43e1893b2d8e04ca61bc6e8014a38b84419bedd
namespace TrialCase49
theorem Trial (n : Nat) : (0 < n) → ((∃ k : Nat, n + k = 0) ∨ (∃ k : Nat, n = k + 1)) := by
  intro h
  right
  exact ⟨n - 1, by omega⟩
#print axioms Trial
end TrialCase49

-- fb466da50c942bb9801f3532f7300c7413c603c5af425db02a673b7e07f71122
namespace TrialCase50
theorem Trial (n : Nat) : (0 < n) → ((∃ k : Nat, n + k = 0) ∨ (∃ k : Nat, n = k + 1)) := by
  intro h





  right





  exact ⟨n - 1, by omega⟩
#print axioms Trial
end TrialCase50

-- fb71b48d2d482e3b3bf67a2228ab1da7ff5b699144dfa3a65ad58c64adeae19a
namespace TrialCase51
theorem Trial (u : Sum Nat Nat) (x : Nat) : (u = Sum.inl x) → ((u.elim id (fun n => n + 1) = x) ∨ (u.elim (fun n => n + 1) id = x)) := by
  intro h
  rw [h]




  simp
#print axioms Trial
end TrialCase51
