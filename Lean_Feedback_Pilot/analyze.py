"""Recalculate policy scores and paired estimates from observed calls, without model inference."""
import argparse
import csv
import itertools
import json
import random
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from run import digest, read_rows, save_json


ACTIONS = ('root', 'branch', 'last')
CELLS = ('S00','S01','S10','S11')
FIXED = tuple(f'{a}{d}' for a in ACTIONS for d in (0,1))


def fraction(rows, field):
    return {'solved':sum(r[field] for r in rows), 'n':len(rows),
            'rate':statistics.mean(r[field] for r in rows)}


def quantile(values, q):
    ordered=sorted(values); i=q*(len(ordered)-1); j=int(i); k=min(j+1,len(ordered)-1)
    return ordered[j]*(1-(i-j))+ordered[k]*(i-j)


def paired(rows, value):
    """Theorem bootstrap, with seeds and traces always retained inside a cluster."""
    vals=[value(r) for r in rows]
    by_task=defaultdict(list)
    for r,x in zip(rows,vals):by_task[r['theorem']].append(x)
    means=[statistics.mean(by_task[k]) for k in sorted(by_task)]
    rng=random.Random(57319); n=len(means)
    boot=[sum(rng.choices(means,k=n))/n for _ in range(10000)]
    families=sorted({r['family'] for r in rows})
    leave_out=[statistics.mean(x for r,x in zip(rows,vals) if r['family']!=f) for f in families] if len(families)>1 else []
    return {'mean':statistics.mean(means), 'positive':sum(x>0 for x in vals),
            'negative':sum(x<0 for x in vals), 'zero':sum(x==0 for x in vals),
            'theorems':n,'theorem_bootstrap_95':[quantile(boot,.025),quantile(boot,.975)],
            'leave_one_family_out':[min(leave_out),max(leave_out)] if leave_out else None}


def csv_out(path, rows):
    if not rows:return
    with path.open('w',newline='',encoding='utf-8-sig') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)


def score(run_dir, episode_path, supplement=None):
    calls=read_rows(run_dir/'calls.jsonl'); manifest=json.loads((run_dir/'manifest.json').read_text())
    if digest(episode_path)!=manifest['episodes_sha256']:raise ValueError('Episodes do not match the run manifest.')
    episodes={(e['theorem'],e['kind']):e for e in read_rows(episode_path) if e['theorem'] in manifest['theorems']}
    lookup={(c['theorem'],c['kind'],c['replicate'],c['component'],c['detailed']):c for c in calls}
    required={(t,k,s,a,d) for (t,k),s,a,d in itertools.product(episodes,manifest['seeds'],('select',*ACTIONS),(0,1))}
    if set(lookup)!=required or len(calls)!=len(lookup):raise ValueError('Incomplete or duplicate panel calls')
    if len(calls)!=manifest['expected_backend_calls']:raise ValueError('Manifest call count mismatch')
    clean=None; presentation=[]
    if supplement:
        supp=read_rows(supplement/'calls.jsonl'); sman=json.loads((supplement/'supplement_manifest.json').read_text())
        if len(supp)!=sman['tasks'] or len({r['id'] for r in supp})!=len(supp):raise ValueError('Incomplete or duplicate supplements')
        clean={(r['theorem'],r['replicate']):r for r in supp if r['mode']=='clean_restart'}
        presentation=[r for r in supp if r['mode']!='clean_restart']
    panel=[]; mismatch_count=0; label_counts={str(d):Counter() for d in (0,1)}
    for (t,k),e in sorted(episodes.items()):
        for seed in manifest['seeds']:
            def call(a,d):return lookup[t,k,seed,a,d]
            for a in ('select',*ACTIONS):
                mismatch_count+=int(call(a,0)['input_tokens']!=call(a,1)['input_tokens'])
            row={'theorem':t,'kind':k,'replicate':seed,'family':e['family'], 'rejected':e['rejected']}
            for route_d in (0,1):
                router=call('select',route_d); action=router['action'];row[f'route{route_d}']=action
                label=router['raw'].strip();label_counts[str(route_d)][label]+=1;row[f'letter{route_d}']=label
                for exec_d in (0,1):
                    code=f'S{route_d}{exec_d}';execution=call(action,exec_d)
                    row[code]=int(execution['accepted'])
                    row[code+'_output_tokens']=router['output_tokens']+execution['output_tokens']
                    row[code+'_input_tokens']=router['input_tokens']+execution['input_tokens']
                    row[code+'_checks']=int(execution['suffix'] is not None)
            for action,d in itertools.product(ACTIONS,(0,1)):
                c=call(action,d); field=f'{action}{d}';row[field]=int(c['accepted'])
                row[field+'_output_tokens']=c['output_tokens'];row[field+'_input_tokens']=c['input_tokens']
            if k in ('reachable','dead_end'):
                deepest='last' if k=='reachable' else 'branch'
                for d in (0,1):
                    row[f'viable{d}']=row[f'{deepest}{d}']
            if clean is not None:
                cc=clean[t,seed];row['clean']=int(cc['accepted']);row['clean_output_tokens']=cc['output_tokens'];row['clean_input_tokens']=cc['input_tokens']
            row['route_changed']=int(row['route0']!=row['route1'])
            for d in (0,1):row[f'ceiling{d}']=max(row[f'{a}{d}'] for a in ACTIONS)
            if not row['route_changed'] and (row['S10']!=row['S00'] or row['S11']!=row['S01']):
                raise ValueError('Selector effect without an action change.')
            if k=='dead_end' and (row['last0'] or row['last1']):raise ValueError('A countermodel-certified impossible continuation verified.')
            panel.append(row)
    if mismatch_count:raise ValueError(f'{mismatch_count} unequal-length treatment pairs.')
    fields=list(CELLS+FIXED)+(['clean'] if clean is not None else [])
    reference_fields=['ceiling0','ceiling1']+(['viable0','viable1'] if all('viable0' in r for r in panel) else [])
    metrics={f:fraction(panel,f) for f in fields+reference_fields}
    costs={f:{s:statistics.mean(r[f+'_'+s] for r in panel) for s in ('input_tokens','output_tokens')} for f in fields}
    contrast=[('S10_minus_S00','S10','S00'),('S01_minus_S00','S01','S00'),('S11_minus_S00','S11','S00'),
              ('S11_minus_S01','S11','S01'),('S11_minus_S10','S11','S10'),('S11_minus_branch0','S11','branch0')]
    if clean is not None:contrast.append(('S11_minus_clean','S11','clean'))
    effects={name:paired(panel,lambda r,x=x,y=y:r[x]-r[y]) for name,x,y in contrast}
    effects['interaction']=paired(panel,lambda r:r['S11']-r['S10']-r['S01']+r['S00'])
    groups={g:{str(k):{f:fraction(rows,f) for f in fields} for k,rows0 in
               itertools.groupby(sorted(panel,key=lambda a:a[g]),key=lambda a:a[g]) if (rows:=list(rows0))}
            for g in ('kind','replicate','family')}
    repeated=defaultdict(list)
    for c in calls:repeated[(c['prompt_sha256'],c['seed'],c['component']=='select')].append(c)
    repeated_groups=[g for g in repeated.values() if len(g)>1]
    duplicate_check={'repeat_prompt_seed_groups':len(repeated_groups),
                     'groups_with_different_raw_text':sum(len({r['raw'] for r in g})>1 for g in repeated_groups),
                     'execution_groups_with_different_acceptance':sum('accepted' in g[0] and len({r['accepted'] for r in g})>1 for g in repeated_groups)}
    selector_stability={str(d):sum(len({lookup[t,k,s,'select',d]['action'] for s in manifest['seeds']})>1 for t,k in episodes) for d in (0,1)}
    presentation_scores=[]
    for other in presentation:
        t=other['theorem'];k=other['kind'];s=other['replicate'];base=lookup[t,k,s,'select',1]
        better=lookup[t,k,s,other['action'],1]['accepted']; old=lookup[t,k,s,base['action'],1]['accepted']
        ordered_labels=list(base['option_order']); base_position=ordered_labels.index(base['raw'].strip())
        new_position=[a[0] for a in other['display_order']].index(other['raw'].strip())
        presentation_scores.append({'theorem':t,'kind':k,'mode':other['mode'],'base_action':base['action'],
              'input_token_difference':other['input_tokens']-base['input_tokens'],'new_action':other['action'],'base_letter':base['raw'].strip(),'new_letter':other['raw'].strip(),
              'action_change':int(base['action']!=other['action']),'letter_change':int(base['raw'].strip()!=other['raw'].strip()),
              'position_change':int(base_position!=new_position),'solved_before':int(old),'solved_after':int(better)})
    presentation_summary={}
    for mode,group in itertools.groupby(sorted(presentation_scores,key=lambda a:a['mode']),key=lambda a:a['mode']):
        rows=list(group);presentation_summary[mode]={'n':len(rows),'max_abs_input_token_difference':max(abs(r['input_token_difference']) for r in rows),**{f:sum(r[f] for r in rows) for f in
              ('action_change','letter_change','position_change','solved_before','solved_after')}}
    action_hist={str(d):dict(Counter(r[f'route{d}'] for r in panel)) for d in (0,1)}
    total_changes=sum(r['route_changed'] for r in panel)
    execs=[c for c in calls if c['component']!='select']
    decision_by_kind={g:{'changes':sum(r['route_changed'] for r in panel if r['kind']==g),
        'choices':{str(d):dict(Counter(r[f'route{d}'] for r in panel if r['kind']==g)) for d in (0,1)}} for g in groups['kind']}
    summary={'theorems':len(manifest['theorems']), 'episodes':len(episodes),'seeds':manifest['seeds'],'panel_rows':len(panel),
             'backend_calls':len(calls),'output_tokens_total':sum(c['output_tokens'] for c in calls),
             'selector_calls':len(calls)-len(execs),'executor_calls':len(execs),'executor_accepted':sum(c['accepted'] for c in execs),
             'executor_status':dict(Counter(c['status'] for c in execs)),'metrics':metrics,'costs':costs,'effects':effects,'groups':groups,
             'changes':total_changes,'letter_counts':{k:dict(v) for k,v in label_counts.items()},'action_counts':action_hist,
             'decisions_by_kind':decision_by_kind,'matched_prompt_pairs':len(calls)//2,'unequal_input_token_pairs':mismatch_count,
             'duplicate_check':duplicate_check,'episodes_with_greedy_action_varying_across_seeds':selector_stability,
             'presentation':presentation_summary}
    return panel,summary,presentation_scores


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',type=Path,required=True)
    p.add_argument('--episodes',type=Path,required=True);p.add_argument('--supplement',type=Path);p.add_argument('--out',type=Path,required=True)
    args=p.parse_args();rows,summary,presentation=score(args.run,args.episodes,args.supplement)
    args.out.mkdir(parents=True,exist_ok=True);csv_out(args.out/'panel.csv',rows)
    if presentation:csv_out(args.out/'presentation.csv',presentation)
    save_json(args.out/'summary.json',summary)
    print('Four cells', {f:(summary['metrics'][f]['solved'],len(rows)) for f in CELLS},flush=True)


if __name__=='__main__':main()
