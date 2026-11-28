"""Controlled paired failures. Reference solutions and labels never enter model prompts."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Family:
    name: str
    binders: str
    premises: tuple
    intros: str
    goal: str
    witness: str


FAMILIES = (
    Family('pair', '(P Q F W : Prop)', ('P', 'Q'), 'hp hq', 'P ∧ Q', 'exact ⟨hp, hq⟩'),
    Family('project', '(P Q F W : Prop)', ('P ∧ Q',), 'h', 'Q', 'exact h.2'),
    Family('apply', '(P Q F W : Prop)', ('P', 'P → Q'), 'hp f', 'Q', 'exact f hp'),
    Family('compose', '(P Q R F W : Prop)', ('P', 'P → Q', 'Q → R'), 'hp f g', 'R', 'exact g (f hp)'),
    Family('swap_or', '(P Q F W : Prop)', ('P ∨ Q',), 'h', 'Q ∨ P', 'exact h.elim Or.inr Or.inl'),
    Family('swap_and', '(P Q F W : Prop)', ('P ∧ Q',), 'h', 'Q ∧ P', 'exact ⟨h.2, h.1⟩'),
    Family('symmetry', '(F W : Prop) (a b : Nat)', ('a = b',), 'h', 'b = a', 'exact h.symm'),
    Family('transitivity', '(F W : Prop) (a b c : Nat)', ('a = b', 'b = c'), 'h₁ h₂', 'a = c', 'exact h₁.trans h₂'),
)
FOILS = ('F', 'F ∧ True', 'False ∨ F')
BAD_TACTICS = ('exact junk', 'exact Bool.true', 'exact missingAuxiliary')


def cases():
    catalog = []
    for i, family in enumerate(FAMILIES):
        for j, foil in enumerate(FOILS):
            good_left = (i + j) % 2 == 0
            left, right = (family.goal, foil) if good_left else (foil, family.goal)
            conclusion = f'(({left}) ∨ ({right}))'
            statement = ' → '.join([*(f'({x})' for x in family.premises), conclusion])
            decl = f'theorem Trial {family.binders} (junk : W) : {statement} := by'
            intro = 'intro ' + family.intros
            branch = 'left' if good_left else 'right'
            other = 'right' if good_left else 'left'
            bad = BAD_TACTICS[(i + 2 * j) % len(BAD_TACTICS)]
            catalog.append(dict(theorem=f'T{3*i+j+1:02}', family=family.name, declaration=decl,
                                reference=[intro, branch, family.witness], rejected=bad,
                                traces={'reachable':[intro, branch], 'dead_end':[intro, other]}))
    return catalog
