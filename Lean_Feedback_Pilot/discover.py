"""Collect unassisted failures with a one-tactic-at-a-time Lean agent on public exercises."""
import argparse
import concurrent.futures
import json
import os
import shutil
from pathlib import Path
from run import WEIGHT_SHA, digest, read_rows, recover_log, save_json
from study.checker import HEADER, clean_suffix, snapshot, verify
from study.model import CHAT_ANSWER, CHAT_OPEN, render_state, stable_seed, start_server
from study.textbook import exercises


DISCOVERY_SEEDS=(20261001,20261002)
MAX_STEPS=6
MAX_STEP_TOKENS=32
PANEL_SIZE=12


def goal_key(state):
    return '\n'.join(line.strip() for line in state.splitlines() if not line.startswith('case '))


def next_tactic(client,decl,current,seed):
    script='\n'.join([decl,*('  '+t for t in current['prefix'])])
    prompt=(CHAT_OPEN+'Prove this theorem one tactic at a time. Produce a single complete Lean 4 tactic '
            'for the first open goal. The code environment imports Lean.\n'+decl+'\n'+render_state(current)
            +CHAT_ANSWER+'```lean4\nimport Lean\n\n'+script+'\n')
    ids=list(client.tokens(prompt))
    request={'prompt':ids,'n_predict':MAX_STEP_TOKENS,'temperature':0.65,'top_p':0.95,'top_k':40,
             'repeat_penalty':1.0,'seed':seed,'cache_prompt':True,'stream':False,'stop':['```','<|im_end|>']}
    response=client.call('/completion',request)
    if response.get('truncated') or response['tokens_predicted']>MAX_STEP_TOKENS:
        raise ValueError('Discovery context or output budget exceeded')
    raw=response['content']
    suffix=None;reason='no_tactic_within_budget'
    # The model can place comments or blank lines before the tactic. Read the first
    # complete executable line within the same 32-token proposal; charge the full output.
    for line in raw.splitlines(keepends=True):
        tactic=line.strip()
        if tactic.startswith('·'):tactic=tactic[1:].lstrip()
        if not tactic or tactic.startswith('--'):continue
        if response.get('stop_type')=='limit' and not line.endswith(('\r','\n')):
            reason='unfinished_line_at_token_cap';break
        if tactic.endswith('=>') or tactic in ('by','{','}'):
            reason='incomplete_layout_block';break
        suffix,reason=clean_suffix(tactic);break
    return {'raw':raw,'candidate':suffix,'format_error':reason,'seed':seed,'input_tokens':len(ids),
            'output_tokens':response['tokens_predicted'],'stop_type':response.get('stop_type')}


def current_goals(checked,decl):
    errors=[m for m in checked['messages'] if m['severity']=='error']
    decl_last_line=(HEADER+decl).count('\n')+1
    if not errors or any(m.get('kind')!='Tactic.unsolvedGoals' or m['pos']['line']!=decl_last_line for m in errors):
        return None
    if len(errors)!=1 or not errors[0]['data'].startswith('unsolved goals\n'):return None
    return errors[0]['data'].removeprefix('unsolved goals\n')


def eligible_episode(ex,history,bad,diagnostic):
    last=history[-1]; root=history[0]
    if goal_key(last['state'])==goal_key(root['state']):return None
    previous=next((x for x in reversed(history[1:-1]) if goal_key(x['state']) not in
                   (goal_key(last['state']),goal_key(root['state']))),None)
    if previous is None:return None
    actions={}
    for key,item in [('root',root),('branch',previous),('last',last)]:
        audited=snapshot(ex['declaration'],item['prefix'])
        if goal_key(audited['state'])!=goal_key(item['state']):
            raise ValueError(f'Checkpoint replay changed for {ex["theorem"]}: {item}, {audited}')
        actions[key]=audited
    return {'theorem':ex['theorem'],'family':ex['family'],'kind':'observed','declaration':ex['declaration'],
            'rejected':bad,'diagnostic':diagnostic,'actions':actions}


def discover(client,ex,root,seed):
    decl=ex['declaration']; states=[root];steps=[];episode=None;outcome='depth_limit'
    for step in range(1,MAX_STEPS+1):
        state=states[-1]; proposal=next_tactic(client,decl,state,stable_seed('discovery',ex['theorem'],seed,step))
        record={'step':step,'before':state,**proposal};steps.append(record)
        if proposal['format_error']:
            record['status']=proposal['format_error'];outcome='format_failure';break
        tactic=proposal['candidate']; checked=verify(decl,state['prefix'],tactic)
        record['checker']=checked
        if checked['accepted']:
            record['status']='solved';outcome='solved';break
        next_state=current_goals(checked,decl)
        if next_state is not None:
            record['status']='advanced' if goal_key(next_state)!=goal_key(state['state']) else 'same_state'
            states.append({'prefix':state['prefix']+[tactic],'state':next_state});continue
        errors=[m for m in checked['messages'] if m['severity']=='error' and m['pos']['line']>HEADER.count('\n')+1]
        if not errors:
            record['status']=checked['status'];outcome='no_local_diagnostic';break
        record['status']='rejected'
        episode=eligible_episode(ex,states,tactic,'\n'.join(m['data'] for m in errors))
        outcome='eligible_failure' if episode else 'shallow_or_repeated_failure';break
    return {'id':f"{ex['theorem']}/{seed}",'theorem':ex['theorem'],'family':ex['family'],'seed':seed,
            'outcome':outcome,'steps':steps,'eligible_episode':episode}


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--server',required=True);ap.add_argument('--model',required=True)
    ap.add_argument('--lean',default='lean');ap.add_argument('--out',type=Path,required=True);ap.add_argument('--workers',type=int,default=4)
    args=ap.parse_args();os.environ['LEAN_BIN']=str(Path(shutil.which(args.lean) or args.lean).resolve())
    if digest(args.model)!=WEIGHT_SHA:raise SystemExit('Model hash mismatch.')
    out=args.out;out.mkdir(parents=True,exist_ok=True); all_ex=exercises()
    manifest={'model_sha256':WEIGHT_SHA, 'discovery_seeds':list(DISCOVERY_SEEDS),'max_steps':MAX_STEPS,
              'max_step_tokens':MAX_STEP_TOKENS,'all_theorems':[e['theorem'] for e in all_ex],
              'panel_size_cap':PANEL_SIZE,'source_sha256':digest(__file__),
              'textbook_sha256':digest(Path(__file__).parent/'study/textbook.py')}
    mp=out/'discovery_manifest.json'
    if mp.exists() and json.loads(mp.read_text())!=manifest:raise SystemExit('Discovery manifest changed. Use a fresh output directory.')
    save_json(mp,manifest)
    lp=out/'discovery.jsonl'; records=recover_log(lp); done={x['id'] for x in records}
    roots={e['theorem']:snapshot(e['declaration'],[]) for e in all_ex}
    todo=[(e,s) for e in all_ex for s in DISCOVERY_SEEDS if f"{e['theorem']}/{s}" not in done]
    if todo:
        with start_server(args.server,args.model,out/'discover_server.log',args.workers) as client, lp.open('a') as log:
            with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
                fs=[pool.submit(discover,client,e,roots[e['theorem']],s) for e,s in todo]
                for f in concurrent.futures.as_completed(fs):
                    row=f.result();log.write(json.dumps(row,ensure_ascii=False)+'\n');log.flush();records.append(row)
                    if len(records)%8==0:print(f'{len(records)}/{len(all_ex)*len(DISCOVERY_SEEDS)} discovery attempts',flush=True)
    expected={f"{e['theorem']}/{s}" for e in all_ex for s in DISCOVERY_SEEDS}
    if len(records)!=len(expected) or {r['id'] for r in records}!=expected:raise ValueError('Discovery census incomplete or duplicated.')
    chosen={}
    for r in sorted(records,key=lambda x:(x['theorem'],x['seed'])):
        if r['eligible_episode'] and r['theorem'] not in chosen and len(chosen)<PANEL_SIZE:
            chosen[r['theorem']]={**r['eligible_episode'],'discovery_id':r['id']}
    (out/'eligible.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in chosen.values()),encoding='utf-8')
    from collections import Counter
    print(dict(Counter(r['outcome'] for r in records)),f'{len(chosen)} selected theorems',flush=True)


if __name__=='__main__':main()
