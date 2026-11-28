"""Secondary descriptive checks. The four registered success cells are untouched."""
import argparse
import collections
import concurrent.futures
import json
import os
from pathlib import Path
from design import ACTIONS,CAP,LETTERS,PERMS,ROOT,read_lines,schedule
from score_cross import CELLS,STAGES,analyze,choose,load_stage
from verification import check,uncomment

def compare_cached_routes(episodes,bank):
    initial=read_lines(ROOT/'results/runtime_check/first_route_scores.jsonl')
    old={r['id']:r for r in initial}
    deltas=[]
    for k,r in old.items():
        t=bank[k]
        if (r['input_ids_sha256'],r['seed'],r['prompt_sha256'])!=(t['input_ids_sha256'],t['seed'],t['prompt_sha256']):raise ValueError(k)
        deltas.append(max(abs(r['probabilities'][x]-t['probabilities'][x]) for x in LETTERS))
    decisions=[]
    for eid,e in episodes.items():
        if all(k in old for k in e['routes']):
            a=choose(e,old)[0];b=choose(e,bank)[0]
            decisions.append(dict(episode=eid,previous=a,current=b))
    return dict(comparable_calls=len(deltas),identical_vectors=sum(d==0 for d in deltas),
                mean_max_abs_probability_difference=sum(deltas)/len(deltas),max_abs_probability_difference=max(deltas),
                comparable_decisions=len(decisions),same_decision=sum(r['previous']==r['current'] for r in decisions),decisions=decisions)

def try_comment(raw):
    # Only comment delimiters can be added; no proof tactic is introduced.
    for n in range(1,raw.count('/-')+1):
        v=raw+'\n'+' -/'*n
        try:uncomment(v)
        except ValueError:continue
        return v
    return None

def formatting_sensitivity(jobs,episodes,units,banks):
    eligible=[];counts=collections.Counter()
    for stage,bank in banks.items():
        for k,r in bank.items():
            if r['mode']=='exec' and r['output_tokens']==CAP and r['stop']=='limit' and r['verification']['status']=='unclosed_comment_or_string':
                counts[stage]+=1;v=try_comment(r['raw'])
                if v is not None:eligible.append((stage,k,v))
    def test(task):
        s,k,v=task;j=jobs[k];checked=check(j['declaration'],j['prefix'],v)
        return dict(stage=s,id=k,accepted=checked['accepted'],status=checked['status'],axioms=checked['axioms'],suffix=checked['suffix'])
    with concurrent.futures.ThreadPoolExecutor(4) as pool:audit=list(pool.map(test,eligible))
    extra={(r['stage'],r['id']) for r in audit if r['accepted']}
    cells={co:{k:0 for k in CELLS} for co in ('holdout','textbook')}
    for u in units:
        e=episodes[u['episode']]
        for cell,(s,t) in CELLS.items():
            a=choose(e,banks[s])[0];k=u['forced'][a]
            cells[e['cohort']][cell]+=int(banks[t][k]['verification']['accepted'] or (t,k) in extra)
    return dict(rule='Secondary. For strict misses cut at 192 tokens with an unclosed block comment, append only the missing closing delimiter(s) and check the full original theorem. Main counts use the original output.',open_at_cap=counts,closed_comment_candidates=len(audit),additional_accepted=dict(collections.Counter(s for s,_ in extra)),cells=cells,rechecks=audit)

def interrogation(jobs,episodes,banks,rows):
    detail={}
    for cohort in ('holdout','textbook'):
        records=[r for r in rows if r['cohort']==cohort];z={};detail[cohort]=z
        for s,bank in banks.items():
            letters=collections.Counter();votes=collections.Counter();pair=collections.defaultdict(dict)
            for key,e in episodes.items():
                if e['cohort']!=cohort:continue
                a=choose(e,bank)[0];agree=0
                for p,k in zip(PERMS,e['routes']):
                    largest=max(LETTERS,key=bank[k]['probabilities'].get);letters[largest]+=1;agree+=p[LETTERS.index(largest)]==a
                votes[agree]+=1;pair[e['theorem']][e['kind']]=a
            latest={}
            if cohort=='holdout':
                latest=dict(collections.Counter(('stay' if v['reachable']=='last' else 'retreat')+' on viable / '+('stay' if v['dead_end']=='last' else 'retreat')+' on dead' for v in pair.values()))
            z[s]=dict(raw_top_letters=letters,winning_action_votes=votes,paired_latest_state=latest)
        z['verified_switch_upper_bound']=sum(r['parent_choice']!=r['child_choice'] and max(r['parent_'+a] for a in ACTIONS)>min(r['parent_'+a] for a in ACTIONS) for r in records)
        outcomes={}
        for name,cell,stage in [('selector','DP','parent'),('executor','PD','child')]:
            changed=[]
            for r in sorted(records,key=lambda v:(v['theorem'],v['kind'],v['rep'])):
                d=r[cell]-r['PP']
                if not d:continue
                item=dict(theorem=r['theorem'],kind=r['kind'],rep=r['rep'],gain_or_loss=d)
                for which,role,c,a in [('before','parent','PP',r['parent_choice']),('after',stage,cell,r['child_choice'] if name=='selector' else r['parent_choice'])]:
                    k=r[c+'_job'];j=jobs[k];rec=banks[role][k];v=rec['verification']
                    item[which]=dict(role=role,action=a,job=k,status=v['status'],suffix=v['suffix'],output_tokens=rec['output_tokens'],
                                     declaration=j['declaration'],prefix=j['prefix'])
                changed.append(item)
            outcomes[name]=changed
        z['paired_outcome_changes']=outcomes
    return detail

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--lean',required=True,type=Path);a=parser.parse_args()
    os.environ['LEAN_BIN']=str(a.lean.resolve());jobs,episodes,units=schedule();_,rows,_=analyze()
    banks={s:load_stage(s,jobs)[0] for s in STAGES}
    reports={'rerun_comparison':compare_cached_routes(episodes,banks['parent']),
             'paired_diagnostics':interrogation(jobs,episodes,banks,rows),
             'trailing_comment_sensitivity':formatting_sensitivity(jobs,episodes,units,banks)}
    out=ROOT/'results/analysis'
    for k,v in reports.items():(out/(k+'.json')).write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
    print('Formatting sensitivity:',reports['trailing_comment_sensitivity']['cells'])
if __name__=='__main__':main()
