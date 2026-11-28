"""Replay the exact recorded states and rejected commands, including natural failures."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
from design import ROOT,read_lines
from support import checker

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--lean',required=True,type=Path);a=parser.parse_args()
    os.environ['LEAN_BIN']=str(a.lean.resolve())
    rows=read_lines(ROOT/'data/holdout.jsonl')+read_lines(ROOT/'data/textbook_failures.jsonl')
    expected={}
    for r in rows:
        for state in r['actions'].values():
            k=(r['declaration'],tuple(state['prefix']))
            if expected.setdefault(k,state['state'])!=state['state']:raise ValueError('Multiple snapshots for identical Lean source')
    def state(item):
        (decl,steps),goal=item
        if checker.snapshot(decl,list(steps))['state']!=goal:raise ValueError((decl,steps))
    def reject(r):
        v=checker.verify(r['declaration'],r['actions']['last']['prefix'],r['rejected'])
        errors=[m for m in v['messages'] if m['severity']=='error']
        # The natural-failure discovery stores tactic-local diagnostics only.
        if r['kind']=='observed':errors=[m for m in errors if m['pos']['line']>checker.HEADER.count('\n')+1]
        errors=[m['data'] for m in errors]
        if v['accepted'] or '\n'.join(errors)!=r['diagnostic']:raise ValueError((r['theorem'],r['kind'],errors,r['diagnostic']))
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(state,expected.items()));list(pool.map(reject,rows))
    summary=dict(episodes=len(rows),checkpoint_occurrences=sum(len(r['actions']) for r in rows),distinct_accepted_prefixes_replayed=len(expected),rejected_commands_reproduced=len(rows))
    out=ROOT/'results/audit';out.mkdir(exist_ok=True,parents=True)
    (out/'inputs.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary)
if __name__=='__main__':main()
