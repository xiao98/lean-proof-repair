"""Exactly reconstruct the four scored cells using only the queried chosen-action replays."""
import argparse
import itertools
import json
from pathlib import Path
from run import read_rows, save_json


def costs(records):
    return {'calls':len(records), 'input_tokens':sum(x['input_tokens'] for x in records),
            'output_tokens':sum(x['output_tokens'] for x in records),
            'proof_submissions':sum(x.get('suffix') is not None for x in records)}


def measure(run):
    records=read_rows(run/'calls.jsonl')
    manifest=json.loads((run/'manifest.json').read_text())
    if len(records)!=manifest['expected_backend_calls']:raise ValueError('Incomplete run')
    grouped={}
    for r in records:
        k=(r['theorem'],r['kind'],r['replicate']);grouped.setdefault(k,{})[r['component'],r['detailed']]=r
    all_exec=[]; required_exec=[]; route_only=[]; routers=[];changed=0
    full_scores=[0]*4; replay_scores=[0]*4; reduced_route_contrast=0
    for g in grouped.values():
        routers.extend([g['select',0],g['select',1]])
        a0=g['select',0]['action'];a1=g['select',1]['action']; selected={a0,a1}
        six={(a,d):g[a,d] for a,d in itertools.product(('root','branch','last'),(0,1))}
        chosen={k:v for k,v in six.items() if k[0] in selected}
        all_exec.extend(six.values());required_exec.extend(chosen.values())
        for i,(r,d) in enumerate(itertools.product((0,1),(0,1))):
            key=([a0,a1][r],d)
            full_scores[i]+=int(six[key]['accepted']);replay_scores[i]+=int(chosen[key]['accepted'])
        if a0!=a1:
            changed+=1;route_only.extend([chosen[a0,0],chosen[a1,0]])
            reduced_route_contrast+=int(chosen[a1,0]['accepted'])-int(chosen[a0,0]['accepted'])
    n=len(grouped)
    if not (full_scores==replay_scores and full_scores[2]-full_scores[0]==reduced_route_contrast and
            len(required_exec)==2*n+2*changed and len(route_only)==2*changed):
        raise ValueError('Reduced replay does not exactly recover the measured scores')
    return {'units':n,'switched':changed,'full_cell_success_counts':full_scores,'replayed_cell_success_counts':replay_scores,
            'selector_only_contrast_numerator':reduced_route_contrast,
            'selector_cost_in_all_designs':costs(routers),'full_forced_execution_cost':costs(all_exec),
            'four_absolute_cells_execution_cost':costs(required_exec),'routing_contrast_only_execution_cost':costs(route_only),
            'all_four_scores_reconstructed_exactly':True,
            'interpretation':'Offline accounting using the observed calls and shared seeds; it does not retain every fixed baseline or estimate wall-clock savings.'}


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--run',type=Path,required=True);ap.add_argument('--out',type=Path,required=True)
    args=ap.parse_args();result=measure(args.run);args.out.parent.mkdir(parents=True,exist_ok=True);save_json(args.out,result);print(result)
