"""Independent public exercise set: TPIL4 §3.7, the 17 + 7 formulas, in order."""
import re


FORMULAS = (
    'p ∧ q ↔ q ∧ p',
    'p ∨ q ↔ q ∨ p',
    '(p ∧ q) ∧ r ↔ p ∧ (q ∧ r)',
    '(p ∨ q) ∨ r ↔ p ∨ (q ∨ r)',
    'p ∧ (q ∨ r) ↔ (p ∧ q) ∨ (p ∧ r)',
    'p ∨ (q ∧ r) ↔ (p ∨ q) ∧ (p ∨ r)',
    '(p → (q → r)) ↔ (p ∧ q → r)',
    '((p ∨ q) → r) ↔ (p → r) ∧ (q → r)',
    '¬(p ∨ q) ↔ ¬p ∧ ¬q',
    '¬p ∨ ¬q → ¬(p ∧ q)',
    '¬(p ∧ ¬p)',
    'p ∧ ¬q → ¬(p → q)',
    '¬p → (p → q)',
    '(¬p ∨ q) → (p → q)',
    'p ∨ False ↔ p',
    'p ∧ False ↔ False',
    '(p → q) → (¬q → ¬p)',
    '(p → q ∨ r) → ((p → q) ∨ (p → r))',
    '¬(p ∧ q) → ¬p ∨ ¬q',
    '¬(p → q) → p ∧ ¬q',
    '(p → q) → (¬p ∨ q)',
    '(¬q → ¬p) → (p → q)',
    'p ∨ ¬p',
    '(((p → q) → p) → p)',
)


def exercises():
    records=[]
    for number,statement in enumerate(FORMULAS,1):
        names=[x for x in ('p','q','r') if re.search(rf'\b{x}\b',statement)]
        decl=f"theorem Trial ({' '.join(names)} : Prop) : {statement} := by"
        truth_table=' <;> '.join([*(f'by_cases h{x} : {x}' for x in names),'simp_all'])
        records.append({'theorem':f'E{number:02}', 'family':'constructive' if number<=17 else 'classical',
                        'declaration':decl,'reference':['classical',truth_table]})
    return records
