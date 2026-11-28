"""Generate and validate the matched crossover bank, safely resumable by job ID."""
import argparse
import concurrent.futures
import hashlib
import json
import math
import os
import struct
from pathlib import Path
from tokenizers import Tokenizer
from design import CAP, ROOT, LETTERS, schedule, sha
from fetch_shard import digest
from support.backend import start_server
from verification import check

def run_one(client, tokenizer, job):
    prompt=job['prompt'];route=job['mode']=='route'
    tokens=client.tokens(prompt);original=tokenizer.encode(prompt,add_special_tokens=False).ids
    if tuple(original)!=tokens:raise ValueError(f'Tokenizer mismatch for {job["id"]}')
    opts=dict(prompt=prompt,n_predict=1 if route else CAP,seed=job['seed'],temperature=1 if route else .4,
              top_p=1 if route else .95,top_k=0 if route else 40,min_p=0,repeat_penalty=1,cache_prompt=True)
    if route:
        opts.update(grammar='root ::= "A" | "B" | "C"',n_probs=3,post_sampling_probs=True)
    else: opts['stop']=['```','<|endoftext|>','<|im_end|>']
    result=client.call('/completion',opts,timeout=420)
    if result.get('truncated') or result['tokens_evaluated']!=len(tokens):
        raise ValueError(f'Context truncated or runtime input count differs: {job["id"]}, {len(tokens)}, {result["tokens_evaluated"]}')
    row=dict(id=job['id'],mode=job['mode'],seed=job['seed'],prompt_sha256=sha(prompt),
             input_ids_sha256=hashlib.sha256(struct.pack(f'<{len(tokens)}I',*tokens)).hexdigest(),
             input_tokens=len(tokens),output_tokens=result['tokens_predicted'],raw=result['content'],stop=result.get('stop_type'))
    if route:
        top=result['completion_probabilities'][0]['top_probs']
        row['probabilities']={x['token']:x['prob'] for x in top}
        probs=row['probabilities']
        if set(probs)!=set(LETTERS) or min(probs.values())<=0 or not math.isclose(sum(probs.values()),1,abs_tol=2e-6):raise ValueError(probs)
    else:row['verification']=check(job['declaration'],job['prefix'],row['raw'])
    return row

def blocks(episodes,units):
    """Keep every seed, state and both sides of each theorem in the same block."""
    order={}
    for e in episodes.values():
        names=order.setdefault(e['cohort'],[])
        if e['theorem'] not in names:names.append(e['theorem'])
    assigned={eid:order[e['cohort']].index(e['theorem'])//2 for eid,e in episodes.items()}
    out=[set() for _ in range(6)]
    for eid,e in episodes.items():out[assigned[eid]].update(e['routes'])
    for u in units:out[assigned[u['episode']]].update(u['forced'].values())
    if any(len(b)!=58 for b in out) or len(set.union(*out))!=348:raise ValueError('Block partition changed')
    return out

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('role',choices=['parent','child'])
    for name in ['server','gguf','tokenizer','lean']:parser.add_argument('--'+name,required=True,type=Path)
    parser.add_argument('--block',choices=range(6),type=int,help='Two new and two textbook theorems, in source order')
    parser.add_argument('--workers',type=int,default=4);a=parser.parse_args()
    role=a.role;data=ROOT/'data';target=ROOT/'results'/role;target.mkdir(exist_ok=True,parents=True)
    os.environ['LEAN_BIN']=str(a.lean.resolve())
    model=json.loads((data/f'{role}_weights.json').read_text())
    if model['tokenizer_sha256']!=digest(a.tokenizer) or model['gguf_sha256']!=digest(a.gguf):raise ValueError('Weight or tokenizer hash mismatch')
    jobs,episodes,units=schedule()
    groups=blocks(episodes,units)
    selected=set(jobs) if a.block is None else groups[a.block]
    manifest=dict(role=role,weights=model['gguf_sha256'],tokenizer=model['tokenizer_sha256'],backend=digest(a.server),lean=digest(a.lean),
                  protocol=digest(ROOT/'PROTOCOL.md'),design=digest(ROOT/'design.py'),runner=digest(__file__),verifier=digest(ROOT/'verification.py'),
                  checker=digest(ROOT/'support/checker.py'),backend_code=digest(ROOT/'support/backend.py'),
                  data={n:digest(data/n) for n in ('holdout.jsonl','textbook_failures.jsonl','holdout_certificates.json')},
                  jobs=len(jobs),job_ids=sha('|'.join(sorted(jobs))),workers=a.workers)
    mf=target/'manifest.json'
    if mf.exists() and json.loads(mf.read_text())!=manifest:raise ValueError('Stage manifest has changed')
    mf.write_text(json.dumps(manifest,indent=2)+'\n')
    path=target/'calls.jsonl';done=set()
    if path.exists():
        with path.open('rb+') as f:
            while line:=f.readline():
                if not line.endswith(b'\n'):
                    f.seek(-len(line),1);f.truncate();break
                row=json.loads(line);k=row['id']
                if k not in jobs or k in done or row['prompt_sha256']!=sha(jobs[k]['prompt']):raise ValueError('Invalid existing call')
                done.add(k)
    todo=sorted((j for k,j in jobs.items() if k in selected and k not in done),key=lambda j:(j['mode']!='route',j['prompt'],j['seed']))
    if not todo:return
    tokenizer=Tokenizer.from_file(str(a.tokenizer))
    with start_server(a.server.resolve(),a.gguf.resolve(),target/'server.log',a.workers) as client, path.open('a',buffering=1) as output:
        with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as pool:
            iterator=iter(todo)
            futures={pool.submit(run_one,client,tokenizer,j) for j in [next(iterator) for _ in range(min(len(todo),a.workers))]}
            while futures:
                ready,futures=concurrent.futures.wait(futures,return_when=concurrent.futures.FIRST_COMPLETED)
                for f in ready:
                    row=f.result();output.write(json.dumps(row,ensure_ascii=False)+'\n');output.flush()
                    done.add(row['id'])
                    if len(done)%12==0 or len(done)==len(jobs):
                        os.fsync(output.fileno());print(role,len(done),'/',len(jobs),flush=True)
                    nxt=next(iterator,None)
                    if nxt:futures.add(pool.submit(run_one,client,tokenizer,nxt))

if __name__=='__main__':main()
