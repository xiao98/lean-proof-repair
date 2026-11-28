"""Generate and independently check the reference proofs and dead-branch countermodels."""
import argparse
import concurrent.futures
import json
import re
from pathlib import Path
from study.cases import FAMILIES, FOILS, cases
from study.checker import HEADER, verify
from study.textbook import exercises


def certs():
    for case in cases():
        yield 'witness_'+case['theorem'],case['declaration'],case['reference']
    for index,family in enumerate(FAMILIES):
        arguments=[]
        for names,typ in re.findall(r'\(([^:]+) : (Prop|Nat)\)',family.binders):
            for name in names.split():
                arguments.append('0' if typ=='Nat' else 'False' if name=='F' else 'True')
        for j,foil in enumerate(FOILS):
            implication=' → '.join(['W',*(f'({premise})' for premise in family.premises),f'({foil})'])
            decl=f'theorem Trial : ¬ (∀ {family.binders}, {implication}) := by'
            witnesses=['(by simp)']*(1+len(family.premises))
            term=' '.join(['h',*arguments,*witnesses])
            body=['intro h',f'have bad := {term}','simpa using bad']
            yield f'countermodel_T{3*index+j+1:02}',decl,body
    for case in exercises():
        yield 'textbook_'+case['theorem'],case['declaration'],case['reference']


def compile_cert(entry):
    name,decl,body=entry
    checked=verify(decl,[], '\n'.join(body))
    if not checked['accepted']:
        raise ValueError(f'{name} failed: {checked}')
    return {'name':name,'axioms':checked['axioms']}


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path,default=Path('data'));args=ap.parse_args()
    entries=list(certs())
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool: audit=list(pool.map(compile_cert,entries))
    lean=HEADER+'\n'.join(decl.replace('theorem Trial','theorem '+name)+'\n'+'\n'.join('  '+x for x in body)+'\n' for name,decl,body in entries)
    args.out.mkdir(parents=True,exist_ok=True)
    (args.out/'Certificates.lean').write_text(lean,encoding='utf-8')
    (args.out/'certificates.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f'{len(audit)} certificates accepted in independent Lean processes',flush=True)


if __name__=='__main__':main()
