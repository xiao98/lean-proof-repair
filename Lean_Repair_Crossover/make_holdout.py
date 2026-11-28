"""Generate paired Lean failures and certify each alternative before inference."""
import itertools
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from support import checker

ROOT = Path(__file__).resolve().parent
LEFT = {1, 4, 5, 8, 10, 12}
BADS = ('exact Unit.unit', 'exact Bool.true', 'exact missingLocalLemma')
# family, binders, premises, introduced hypotheses, viable and dead goals,
# viable proof, arguments witnessing the false universal, closed false goal.
CASES = [
('strict_add_order','(a b k : Nat)',['a < b'],'h','a + k < b + k','b + k < a + k','omega','0 2 3 (by decide)','2 + 3 < 0 + 3'),
('reverse_append','(xs ys zs : List Nat)',['xs = ys'],'h','(xs ++ zs).reverse = zs.reverse ++ ys.reverse','(xs ++ zs).reverse = ys.reverse ++ zs.reverse','simp [h]','[1] [1] [2] rfl','(([1] : List Nat) ++ [2]).reverse = ([1] : List Nat).reverse ++ ([2] : List Nat).reverse'),
('function_congruence','(f g : Nat → Nat) (a b : Nat)',['a = b'],'h','f a = f b','f a = g b','rw [h]','(fun x : Nat => x) (fun x : Nat => x + 1) 3 3 rfl','(3 : Nat) = 4'),
('option_map','(f : Nat → Nat) (a b : Nat)',['a = b'],'h','Option.map f (some a) = some (f b)','Option.map f (some a) = some b','simp [h]','(fun x : Nat => x + 1) 2 2 rfl','(some 3 : Option Nat) = some 2'),
('bool_negation','(b c : Bool)',['b = !c'],'h','(!b) = c','(!b) = (!c)','cases c <;> simp_all','true false rfl','(!true) = (!false)'),
('positive_witness','(n : Nat)',['0 < n'],'h','∃ k : Nat, n = k + 1','∃ k : Nat, n + k = 0','exact ⟨n - 1, by omega⟩',None,None),
('singleton_membership','(x y : Nat)',['x = y'],'h','x ∈ ([y] : List Nat)','y + 1 ∈ ([x] : List Nat)','simp [h]','2 2 rfl','3 ∈ ([2] : List Nat)'),
('product_swap','(u v : Nat × Nat)',['u = v'],'h','u.swap.1 = v.2','u.swap.2 = v.2','cases h\nrfl','(1, 2) (1, 2) rfl','(1 : Nat) = 2'),
('map_length','(f : Nat → Nat) (xs ys : List Nat)',['xs.length = ys.length'],'h','(xs.map f).length = ys.length','((xs.map f) ++ ys).length = ys.length','simpa using h','(fun x : Nat => x) [1] [1] rfl','([1, 1] : List Nat).length = ([1] : List Nat).length'),
('modus_tollens','(P Q : Prop)',['P → Q','¬ Q'],'h hn','¬ P','P','exact fun hp => hn (h hp)',None,None),
('remainder_bound','(n k : Nat)',['0 < k'],'h','n % k < k','n % k = 0','exact Nat.mod_lt n h','5 3 (by decide)','(5 : Nat) % 3 = 0'),
('sum_elimination','(u : Sum Nat Nat) (x : Nat)',['u = Sum.inl x'],'h','u.elim id (fun n => n + 1) = x','u.elim (fun n => n + 1) id = x','simp [h, Sum.elim]','(Sum.inl 2) 2 rfl','(3 : Nat) = 2')
]

def family(pair):
    i,(topic,binders,premises,hyps,good,bad,suffix,args,closed)=pair
    theorem=f'H{i:02}'
    arrows=' → '.join(f'({p})' for p in premises)
    alternatives=(good,bad) if i in LEFT else (bad,good)
    decl=f'theorem Trial {binders} : {arrows} → (({alternatives[0]}) ∨ ({alternatives[1]})) := by'
    negative=f'theorem Trial : ¬ (∀ {binders}, {arrows} → ({bad})) := by'
    if topic=='positive_witness':
        neg_proof='intro allBranches\nrcases allBranches 1 (by decide) with ⟨k, hk⟩\nomega'
    elif topic=='modus_tollens':
        neg_proof='intro allBranches\nexact allBranches False False (fun t => t) (fun t => t)'
    else:
        neg_proof=f'intro allBranches\nhave noProof : ¬ ({closed}) := by decide\nexact noProof (allBranches {args})'
    intro='intro '+hyps
    live='left' if i in LEFT else 'right'
    dead='right' if i in LEFT else 'left'
    cert=[]
    for label,definition,prefix,proof in [('reachable',decl,[intro,live],suffix),('dead_end',negative,[],neg_proof)]:
        result=checker.verify(definition,prefix,proof)
        if not result['accepted']:raise ValueError((topic,label,result))
        cert.append(dict(theorem=theorem,kind=label,declaration=definition,prefix=prefix,suffix=proof,axioms=result['axioms']))
    init=checker.snapshot(decl,[]);branch=checker.snapshot(decl,[intro])
    entries=[]
    for kind,step in [('reachable',live),('dead_end',dead)]:
        last=checker.snapshot(decl,[intro,step]);rejected=BADS[(i-1)%3]
        failed=checker.verify(decl,last['prefix'],rejected)
        errors=[m['data'] for m in failed['messages'] if m.get('severity')=='error']
        if not errors or failed['accepted']:raise ValueError((topic,rejected))
        entries.append(dict(theorem=theorem,family=topic,kind=kind,declaration=decl,rejected=rejected,diagnostic='\n'.join(errors),
                            actions=dict(root=init,branch=branch,last=last)))
    return entries,cert

if __name__=='__main__':
    with ThreadPoolExecutor(max_workers=4) as pool:out=list(pool.map(family,enumerate(CASES,1)))
    data=ROOT/'data'
    (data/'holdout.jsonl').write_text(''.join(json.dumps(e,ensure_ascii=False)+'\n' for rows,_ in out for e in rows))
    (data/'holdout_certificates.json').write_text(json.dumps(list(itertools.chain.from_iterable(c for _,c in out)),ensure_ascii=False,indent=2)+'\n')
    print('24 episodes, 12 constructive certificates and 12 counterexample certificates passed.')
