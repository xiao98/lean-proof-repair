"""Exact query counts and sharp empirical contrast bounds for this finite output bank."""
from collections import Counter
import json
from design import ROOT,schedule
from score_cross import CELLS,CONTRASTS,STAGES,choose,load_stage

def bounds(weights,known):
    """Sharp lower/upper contrast numerators for unrestricted missing binary outcomes."""
    fixed=sum(w*known[q] for q,w in weights.items() if q in known)
    missing=[w for q,w in weights.items() if q not in known]
    return fixed+sum(min(0,w) for w in missing),fixed+sum(max(0,w) for w in missing)

def accounting(episodes,units,banks):
    used={cell:Counter() for cell in CELLS};forced=set();dead=set()
    for u in units:
        e=episodes[u['episode']]
        choice={s:choose(e,banks[s])[0] for s in STAGES}
        for t in STAGES:
            forced.update((t,k) for k in u['forced'].values())
            if e['kind']=='dead_end':dead.add((t,u['forced']['last']))
        for cell,(s,t) in CELLS.items():used[cell][(t,u['forced'][choice[s]])]+=1
    selected=set().union(*used.values());actual={q:int(banks[q[0]][q[1]]['verification']['accepted']) for q in forced}
    if any(actual[q] for q in dead):raise ValueError('Dead-branch certificate contradicted')
    def budget(qs):
        return dict(distinct_continuations=len(qs),emitted_tokens=sum(banks[s][k]['output_tokens'] for s,k in qs),
                    full_input_tokens=sum(banks[s][k]['input_tokens'] for s,k in qs))
    out=dict(units=len(units),full_bank=budget(forced),selected_bank=budget(selected),
             with_dead_end_certificates=budget(selected-dead),contrasts={})
    for c,coef in CONTRASTS.items():
        w=Counter()
        for cell,v in coef.items():
            for q,m in used[cell].items():w[q]+=v*m
        w={q:v for q,v in w.items() if v};known={q:0 for q in dead}
        order=sorted((q for q in w if q not in known),key=lambda q:(-abs(w[q]),q))
        lower,upper=bounds(w,known);trajectory=[dict(measured=0,low=lower,high=upper)]
        for i,q in enumerate(order,1):
            known[q]=actual[q];left,right=bounds(w,known)
            if left<lower or right>upper or upper-lower-(right-left)!=abs(w[q]):raise ValueError('Invalid interval contraction')
            lower,upper=left,right;trajectory.append(dict(measured=i,low=left,high=right))
        exact=sum(v*actual[q] for q,v in w.items())
        if (lower,upper)!=(exact,exact):raise ValueError('Missing contrast outcome')
        out['contrasts'][c]=dict(nonzero_coefficients=len(w),minimal_black_box_budget=budget(set(w)),
                                 certified_budget=budget(set(order)),exact_success_count_difference=exact,
                                 bounds_in_count_units=trajectory)
    return out

def main():
    jobs,episodes,units=schedule();banks={s:load_stage(s,jobs)[0] for s in STAGES}
    summaries={c:accounting(episodes,[u for u in units if episodes[u['episode']]['cohort']==c],banks) for c in ('holdout','textbook')}
    summaries['both_cohorts_cost_only']={k:v for k,v in accounting(episodes,units,banks).items() if k not in ('contrasts','units')}
    (ROOT/'results/analysis/replay_cost.json').write_text(json.dumps(summaries,indent=2)+'\n')
    print('Full/selected/certified continuation budget',summaries['both_cohorts_cost_only'])
if __name__=='__main__':main()
