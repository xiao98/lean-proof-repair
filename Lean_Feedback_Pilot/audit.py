"""Rebuild each distinct accepted proof from raw generations and replay it in a fresh Lean process."""
import argparse
import concurrent.futures
import hashlib
import json
import os
import shutil
from collections import Counter, defaultdict
from pathlib import Path
from run import read_rows, save_json
from study.checker import HEADER, check_source, clean_suffix, source_for
from study.textbook import exercises


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--lean',default='lean');p.add_argument('--project',type=Path,default=Path(__file__).parent)
    p.add_argument('--out',type=Path,required=True);p.add_argument('--workers',type=int,default=3)
    args=p.parse_args();root=args.project.resolve()
    os.environ['LEAN_BIN']=str(Path(shutil.which(args.lean) or args.lean).resolve())
    paths={'controlled':(root/'data/episodes.jsonl',root/'results/controlled/calls.jsonl'),
           'transfer':(root/'results/discovery/eligible.jsonl',root/'results/transfer/calls.jsonl')}
    programs={}; references=defaultdict(list); accepted_counts=Counter()

    def add(source_name, rid, decl, prefix, raw, expected):
        suffix, reason=clean_suffix(raw)
        if reason or suffix!=expected:raise ValueError(f'Raw generation could not reconstruct {source_name}/{rid}.')
        source=source_for(decl,prefix,suffix); digest=hashlib.sha256(source.encode()).hexdigest()
        programs[digest]=source; references[digest].append({'cohort':source_name,'record':rid})
        accepted_counts[source_name]+=1

    for source_name,(epfile,log) in paths.items():
        if source_name=='transfer' and epfile.exists() and not read_rows(epfile):continue
        episodes={(e['theorem'],e['kind']):e for e in read_rows(epfile)}
        for row in read_rows(log):
            if row.get('accepted') is not True:continue
            e=episodes[row['theorem'],row['kind']]
            add(source_name,row['id'],e['declaration'],e['actions'][row['component']]['prefix'],row['raw'],row['suffix'])
    controlled={e['theorem']:e for e in read_rows(paths['controlled'][0])}
    for row in read_rows(root/'results/supplement/calls.jsonl'):
        if row.get('accepted'):
            add('clean_restart',row['id'],controlled[row['theorem']]['declaration'],[],row['raw'],row['suffix'])
    textbook={e['theorem']:e for e in exercises()}
    for row in read_rows(root/'results/discovery/discovery.jsonl'):
        if row['outcome']!='solved':continue
        latest=row['steps'][-1]; c=latest['checker']
        add('discovery',row['id'],textbook[row['theorem']]['declaration'],latest['before']['prefix'],latest['candidate'],c['suffix'])
    budget_log=root/'results/budget/calls.jsonl'
    if budget_log.exists():
        episodes={(e['theorem'],e['kind']):e for e in read_rows(paths['transfer'][0])}
        budget_rows=read_rows(budget_log)
        if len(budget_rows)!=len(episodes)*6:
            raise ValueError('Nested-budget log is incomplete')
        for row in budget_rows:
            e=episodes[row['theorem'],row['kind']]
            for cap, raw_key in ((48,'first48'), (192,'raw')):
                checked=row[f'check{cap}']
                if checked['accepted']:
                    add(f'nested_{cap}',row['id'],e['declaration'],e['actions'][row['action']]['prefix'],
                        row[raw_key],checked['suffix'])

    def replay(item):
        digest,source=item; result=check_source(source)
        if not result['accepted']:raise ValueError(f'Accepted source {digest} failed independent compilation: {result}')
        return {'sha256':digest,'axioms':result['axioms'],'records':references[digest]}

    args.out.mkdir(parents=True,exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        audit=list(pool.map(replay,sorted(programs.items())))
    with (args.out/'replay_index.jsonl').open('w',encoding='utf-8') as f:
        for row in audit:f.write(json.dumps(row,ensure_ascii=False)+'\n')
    # The companion Lean file is a convenient view. Independent checks above always
    # use the single-theorem original environment and do not gain additional lemmas.
    with (args.out/'VerifiedProofs.lean').open('w',encoding='utf-8') as f:
        f.write(HEADER+'\n')
        for digest,src in sorted(programs.items()):
            name='proof_'+digest[:16]
            body=src.removeprefix(HEADER).replace('theorem Trial ','theorem '+name+' ',1)
            body=body.replace('#print axioms Trial','#print axioms '+name)
            f.write(body+'\n')
    result={'accepted_records':sum(accepted_counts.values()),'unique_verified_sources':len(programs),
            'accepted_by_cohort':dict(accepted_counts),'all_recompiled':True,
            'recompiled_axiom_sets':dict(Counter(', '.join(r['axioms']) or '(none)' for r in audit))}
    save_json(args.out/'audit.json',result);print(result,flush=True)


if __name__=='__main__':main()
