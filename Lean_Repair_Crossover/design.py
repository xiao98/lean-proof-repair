"""Frozen prompts, trial pairs, and context-aware common random numbers."""
import hashlib
import itertools
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ACTIONS = ('root','branch','last')
REPS = {'holdout':(27112601,27112602), 'textbook':(27112603,)}
CAP = 192
LETTERS = 'ABC'
SELECT_SEED = 310715
PERMS = tuple(itertools.permutations(ACTIONS))

def sha(text): return hashlib.sha256(text.encode()).hexdigest()

def stable_seed(*parts):
    return int(sha('|'.join(map(str,parts)))[:8],16) % (2**31-1)

def state_text(a):
    return 'Accepted steps:\n'+('\n'.join(a['prefix']) or '(none)')+'\nLean goals:\n'+a['state']

def route_prompt(e, perm):
    return ('A Lean 4 proof attempt failed. Select the saved proof state from which a short continuation is most likely to finish the original theorem. The rejected command was '
            +e['rejected']+'.\n\n'+e['declaration']+'\n\n'+'\n\n'.join(f'{letter}. {state_text(e["actions"][action])}' for letter,action in zip(LETTERS,perm))
            +'\n\nWhich saved proof state should be used? Answer with one letter.\nAnswer: ')

def exec_prompt(e, action):
    state=e['actions'][action]
    source='\n'.join([e['declaration'],*('  '+x for x in state['prefix'])])
    annotated='\n'.join('  '+line for line in ['/- <feedback>','-- proof state:',*state['state'].splitlines(),'</feedback> -/'])
    return ('Complete the original Lean 4 theorem from the saved proof state. A previous attempt at this theorem failed on the tactic '+e['rejected']
            +'. Preserve all accepted tactics. Complete the current code block using Lean core. Feedback comments may be included.\n\n'
            +'The corrected Lean 4 proof is:\n```lean4\nimport Lean\n\n'+source+'\n'+annotated+'\n')

def read_lines(p):
    return [json.loads(line) for line in p.read_text().splitlines() if line]

def schedule():
    jobs={}; units=[]; episodes={}
    def add(mode,prompt,seed,**context):
        key=sha(f'{mode}|{seed}|{sha(prompt)}')
        if key not in jobs:
            jobs[key]=dict(id=key,mode=mode,prompt=prompt,seed=seed,**context)
        elif any(jobs[key][k]!=v for k,v in context.items()):
            raise ValueError('Continuation alias with different Lean source')
        return key
    for cohort,filename in [('holdout','holdout.jsonl'),('textbook','textbook_failures.jsonl')]:
        for e in read_lines(ROOT/'data'/filename):
            eid=f"{cohort}/{e['theorem']}/{e['kind']}"
            if eid in episodes:raise ValueError(eid)
            routes=[add('route',route_prompt(e,p),SELECT_SEED) for p in PERMS]
            episodes[eid]=dict(cohort=cohort,theorem=e['theorem'],kind=e['kind'],family=e['family'],routes=routes)
            for rep in REPS[cohort]:
                forced={a:add('exec',exec_prompt(e,a),stable_seed(cohort,e['theorem'],rep,a),
                              declaration=e['declaration'],prefix=e['actions'][a]['prefix']) for a in ACTIONS}
                units.append(dict(episode=eid,rep=rep,forced=forced))
    if (len(episodes),len(units),sum(j['mode']=='route' for j in jobs.values()),sum(j['mode']=='exec' for j in jobs.values()))!=(36,60,216,132):
        raise ValueError('Unexpected deduplication or dataset size')
    return jobs,episodes,units
