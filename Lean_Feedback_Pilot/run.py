"""Run the diagnostic interventions and forced-action replays with one frozen model."""
import argparse
import concurrent.futures
import fcntl
import hashlib
import json
import os
import random
import shutil
import subprocess
import time
from pathlib import Path
from study.checker import verify
from study.model import EXEC_LIMIT, SLOT, execute, route, stable_seed, start_server


HERE=Path(__file__).resolve().parent
WEIGHT_SHA='4f0b629850d8168e6c3c1ce2cb604a515db4bc5d35d8399c06f91797825b0802'


def digest(path):
    with open(path,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def save_json(path,value):
    tmp=path.with_suffix(path.suffix+'.tmp'); tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n'); tmp.replace(path)


def read_rows(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def recover_log(path):
    if not path.exists():return []
    data=path.read_bytes()
    if data and not data.endswith(b'\n'):
        length=data.rfind(b'\n')+1
        with path.open('rb+') as f:f.truncate(length)
    return read_rows(path)


def jobs_for(episodes,seeds):
    jobs=[]
    for e in episodes:
        for seed in seeds:
            for d in (0,1):
                for name in ('select','root','branch','last'):
                    key=f"{e['theorem']}/{e['kind']}/{seed}/{name}/{d}"
                    jobs.append((key,e,seed,name,d))
    random.Random(190193).shuffle(jobs)
    return jobs


def one(client,job):
    key,e,seed,name,visible=job
    # Both original traces of a theorem share the same sampling noise for each action.
    noise=stable_seed(seed,e['theorem'],name)
    start=time.monotonic()
    if name=='select':
        value=route(client,e,visible,noise)
    else:
        value=execute(client,e,name,visible,noise)
        checked=verify(e['declaration'],e['actions'][name]['prefix'],value['tactic_text'])
        value.update(checked)
    if value['truncated']:raise ValueError(f'Context window truncated for {key}')
    return {'id':key,'theorem':e['theorem'],'family':e['family'],'kind':e['kind'],
            'replicate':seed,'component':name,'detailed':visible,'wall_s':round(time.monotonic()-start,3),**value}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--server',required=True);ap.add_argument('--model',required=True)
    ap.add_argument('--lean',default='lean');ap.add_argument('--episodes',type=Path,default=HERE/'data/episodes.jsonl')
    ap.add_argument('--output',type=Path,default=HERE/'results/new_run');ap.add_argument('--workers',type=int,default=4)
    ap.add_argument('--seeds',type=int,nargs='+',default=[20261126]);ap.add_argument('--limit-theorems',type=int)
    args=ap.parse_args()
    lean=shutil.which(args.lean) or args.lean
    os.environ['LEAN_BIN']=str(Path(lean).resolve()); server=Path(args.server).resolve()
    model=Path(args.model).resolve(); model_hash=digest(model)
    if model_hash!=WEIGHT_SHA:raise SystemExit('Model hash differs from the frozen pilot configuration.')
    episodes=read_rows(args.episodes); ids=sorted({e['theorem'] for e in episodes})
    if args.limit_theorems:ids=ids[:args.limit_theorems]
    episodes=[e for e in episodes if e['theorem'] in ids]
    if not episodes or args.workers<1:raise SystemExit('At least one episode and worker are required.')
    jobs=jobs_for(episodes,sorted(set(args.seeds))); out=args.output;out.mkdir(parents=True,exist_ok=True)
    with (out/'.lock').open('w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        version=subprocess.run([os.environ['LEAN_BIN'],'--version'],text=True,capture_output=True,check=True).stdout.strip()
        engine=subprocess.run([str(server),'--version'],text=True,capture_output=True,check=True)
        manifest={'experiment':'controlled-paired-lean-feedback-v1','model':'Kimina-Prover-Distill-1.7B Q4_K_M',
                  'hf_quant_repo':'mradermacher/Kimina-Prover-Distill-1.7B-GGUF',
                  'hf_revision':'dc9f900692b2ab8a76914fb560d54c7d2fd9a27d',
                  'weights_sha256':model_hash,'lean':version,'server_version':(engine.stdout+engine.stderr).strip(),
                  'server_binary_sha256':digest(server),'episodes_sha256':digest(args.episodes),
                  'source_sha256':{k:digest(HERE/k) for k in ('study/checker.py','study/model.py','run.py')},
                  'theorems':ids,'episodes':len(episodes),'seeds':sorted(set(args.seeds)),'workers':args.workers,
                  'input_diagnostic_tokens':SLOT,'max_selector_tokens':1,'max_executor_tokens':EXEC_LIMIT,
                  'logical_proof_checks_per_decision':1,'expected_backend_calls':len(jobs)}
        mp=out/'manifest.json'
        if mp.exists() and json.loads(mp.read_text())!=manifest:raise SystemExit('Existing run uses a different manifest. Select a fresh output directory.')
        if not mp.exists():save_json(mp,manifest)
        lp=out/'calls.jsonl'; old=recover_log(lp); done={x['id'] for x in old}
        allowed={j[0] for j in jobs}
        if len(done)!=len(old) or not done<=allowed:raise ValueError('Duplicated or unexpected replay records.')
        todo=[j for j in jobs if j[0] not in done]
        if not todo: print('All calls already complete.');return
        with start_server(server,model,out/'server.log',args.workers) as client, lp.open('a') as log:
            with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
                futures=[pool.submit(one,client,j) for j in todo]
                for f in concurrent.futures.as_completed(futures):
                    row=f.result();log.write(json.dumps(row,ensure_ascii=False)+'\n');log.flush()
                    done.add(row['id'])
                    if len(done)%32==0 or len(done)==len(jobs):print(f'{len(done)}/{len(jobs)} calls',flush=True)
        print('Run complete.',flush=True)


if __name__=='__main__':main()
