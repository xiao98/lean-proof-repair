"""Paired comparisons of the scheduled fixed-state baselines with learned routing."""
import csv
import json
import random
from collections import Counter,defaultdict
from design import ROOT,ACTIONS
from score_cross import CELLS,quantile

def comparison(rows,fixed,cell,intervals):
    diffs=[int(r[fixed])-int(r[cell]) for r in rows]
    by_theorem=defaultdict(list)
    for r,d in zip(rows,diffs):by_theorem[r['theorem']].append(d)
    ci=None
    if intervals:
        rng=random.Random(27112026);names=sorted(by_theorem);values=[]
        contributions={k:(sum(v),len(v)) for k,v in by_theorem.items()}
        for _ in range(10000):
            keys=rng.choices(names,k=len(names))
            values.append(sum(contributions[k][0] for k in keys)/sum(contributions[k][1] for k in keys))
        values.sort();ci=[quantile(values,.025),quantile(values,.975)]
    return dict(fixed_successes=sum(int(r[fixed]) for r in rows),selected_successes=sum(int(r[cell]) for r in rows),n=len(rows),
                gains=sum(d==1 for d in diffs),losses=sum(d==-1 for d in diffs),
                net=sum(diffs),rate=sum(diffs)/len(diffs),cluster_ci=ci,
                per_theorem_net={k:sum(v) for k,v in sorted(by_theorem.items())})
def main():
    out=ROOT/'results/analysis'
    with (out/'paired_results.csv').open() as f:rows=list(csv.DictReader(f))
    result={}
    for cohort in ('holdout','textbook'):
        rr=[r for r in rows if r['cohort']==cohort];result[cohort]={}
        for cell,(_,executor) in CELLS.items():
            result[cohort][cell]={}
            for action in (*ACTIONS,'any'):
                label=executor+'_'+action
                # Cluster intervals for the two end-to-end vs restart comparisons.
                include_interval=cohort=='holdout' and cell in {'PP','DD'} and action=='root'
                result[cohort][cell][action]=comparison(rr,label,cell,include_interval)
    forced_effect={}
    for cohort in ('holdout','textbook'):
        rr=[r for r in rows if r['cohort']==cohort];forced_effect[cohort]={}
        for action in ACTIONS:
            v=comparison(rr,'child_'+action,'parent_'+action,cohort=='holdout')
            v['child_successes']=v.pop('fixed_successes');v['parent_successes']=v.pop('selected_successes')
            forced_effect[cohort][action]=v
    (out/'fixed_executor_swap.json').write_text(json.dumps(forced_effect,indent=2)+'\n')
    (out/'fixed_vs_selected.json').write_text(json.dumps(result,indent=2)+'\n')
    print('Restart vs selected',[(s,result['holdout'][s]['root']['net']) for s in ('PP','DD')])
if __name__=='__main__':main()
