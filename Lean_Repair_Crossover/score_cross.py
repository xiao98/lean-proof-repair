"""Reconstruct every crossover cell from raw selector scores and forced proofs."""
import csv
import json
import math
import random
from collections import Counter,defaultdict
from hashlib import sha256
from pathlib import Path
from design import ACTIONS,CAP,LETTERS,PERMS,ROOT,read_lines,schedule,sha

STAGES=('parent','child')
CELLS={'PP':('parent','parent'),'DP':('child','parent'),'PD':('parent','child'),'DD':('child','child')}
CONTRASTS={'selector':{'DP':1,'PP':-1},'executor':{'PD':1,'PP':-1},
           'total':{'DD':1,'PP':-1},'interaction':{'DD':1,'DP':-1,'PD':-1,'PP':1}}

def digest(p):return sha256(p.read_bytes()).hexdigest()

def load_stage(role,jobs):
    stage=ROOT/'results'/role
    manifest=json.loads((stage/'manifest.json').read_text())
    weights=json.loads((ROOT/'data'/f'{role}_weights.json').read_text())
    expected={'role':role,'weights':weights['gguf_sha256'],'tokenizer':weights['tokenizer_sha256'],'jobs':len(jobs),
              'job_ids':sha('|'.join(sorted(jobs))),'protocol':digest(ROOT/'PROTOCOL.md'),'design':digest(ROOT/'design.py'),
              'runner':digest(ROOT/'run_cross.py'),'verifier':digest(ROOT/'verification.py'),'checker':digest(ROOT/'support/checker.py'),
              'backend_code':digest(ROOT/'support/backend.py'),'data':{n:digest(ROOT/'data'/n) for n in ('holdout.jsonl','textbook_failures.jsonl','holdout_certificates.json')}}
    for k,v in expected.items():
        if manifest[k]!=v:raise ValueError(f'{role}: unexpected manifest {k}')
    rows=read_lines(stage/'calls.jsonl');bank={r['id']:r for r in rows}
    if set(bank)!=set(jobs) or len(bank)!=len(rows):raise ValueError(f'{role}: missing or duplicate model calls')
    for k,j in jobs.items():
        record=bank[k]
        if (record['mode'],record['seed'],record['prompt_sha256'])!=(j['mode'],j['seed'],sha(j['prompt'])):
            raise ValueError(f'{role}: invalid job provenance {k}')
        if record['mode']=='route':
            p=record['probabilities']
            if set(p)!=set(LETTERS) or min(p.values())<=0 or not math.isclose(sum(p.values()),1,abs_tol=2e-6):raise ValueError(k)
        else:
            if not 0<=record['output_tokens']<=CAP:raise ValueError(k)
            v=record['verification']
            if v['accepted']!=(v['status']=='accepted'):raise ValueError(k)
    return bank,manifest

def choose(e,bank):
    scores={a:0. for a in ACTIONS}
    for perm,k in zip(PERMS,e['routes']):
        p=bank[k]['probabilities']
        for letter,action in zip(LETTERS,perm):scores[action]+=math.log(p[letter])/len(PERMS)
    return max(ACTIONS,key=scores.get),scores

def diff(row,coef):return sum(row[key]*value for key,value in coef.items())

def quantile(v,p):
    x=(len(v)-1)*p;lo=math.floor(x);hi=math.ceil(x)
    return (hi-x)*v[lo]+(x-lo)*v[hi] if hi!=lo else v[lo]

def summarize_rows(rows,intervals):
    cluster=defaultdict(list)
    for r in rows:cluster[r['theorem']].append(r)
    bootstrap={c:[] for c in CONTRASTS}
    if intervals:
        rng=random.Random(27112026)
        per_cluster={t:[sum(diff(r,cf) for r in z) for cf in CONTRASTS.values()] for t,z in cluster.items()}
        for _ in range(10000):
            sample=rng.choices(sorted(cluster),k=len(cluster))
            n=sum(len(cluster[t]) for t in sample)
            for i,c in enumerate(CONTRASTS):bootstrap[c].append(sum(per_cluster[t][i] for t in sample)/n)
    contrasts={}
    for c,cf in CONTRASTS.items():
        changes=[diff(r,cf) for r in rows];values=sorted(bootstrap[c])
        contrasts[c]=dict(count=sum(changes),rate=sum(changes)/len(rows),
                          changes=dict(sorted(Counter(changes).items())),
                          cluster_ci=[quantile(values,.025),quantile(values,.975)] if values else None)
    fixed={s:{a:sum(r[f'{s}_{a}'] for r in rows) for a in (*ACTIONS,'any')} for s in STAGES}
    return dict(n=len(rows),theorems=len(cluster),cells={c:sum(r[c] for r in rows) for c in CELLS},contrasts=contrasts,fixed=fixed)

def write_csv(p,rows):
    with p.open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)

def analyze():
    jobs,episodes,units=schedule()
    banks={};manifest={}
    for s in STAGES:banks[s],manifest[s]=load_stage(s,jobs)
    if manifest['parent']['weights']==manifest['child']['weights']:raise ValueError('Checkpoints are identical')
    for field in ('tokenizer','backend','lean','data','protocol','design','runner','verifier','checker','backend_code','workers','job_ids'):
        if manifest['parent'][field]!=manifest['child'][field]:raise ValueError(f'Stage mismatch {field}')
    for k in jobs:
        if banks['parent'][k]['input_ids_sha256']!=banks['child'][k]['input_ids_sha256']:raise ValueError(f'Different semantic input {k}')
    routing={};routers=[]
    for eid,e in episodes.items():
        routing[eid]={}
        for s in STAGES:
            choice,scores=choose(e,banks[s]);routing[eid][s]=choice
            routers.append(dict(episode=eid,cohort=e['cohort'],theorem=e['theorem'],kind=e['kind'],stage=s,choice=choice,**scores))
    rows=[]
    for u in units:
        eid=u['episode'];e=episodes[eid];choice=routing[eid]
        row=dict(episode=eid,cohort=e['cohort'],theorem=e['theorem'],family=e['family'],kind=e['kind'],rep=u['rep'],
                 parent_choice=choice['parent'],child_choice=choice['child'])
        for s in STAGES:
            for a,k in u['forced'].items():row[f'{s}_{a}']=int(banks[s][k]['verification']['accepted'])
            row[f'{s}_any']=max(row[f'{s}_{a}'] for a in ACTIONS)
            if e['kind']=='dead_end' and row[f'{s}_last']:raise ValueError('Inconsistent with formal counterexample')
        for c,(router,executor) in CELLS.items():
            a=choice[router];row[c]=row[f'{executor}_{a}'];row[c+'_job']=u['forced'][a]
        rows.append(row)
    summary={}
    for cohort in ('holdout','textbook'):
        rr=[r for r in rows if r['cohort']==cohort];es=[e for e in episodes if episodes[e]['cohort']==cohort]
        result=summarize_rows(rr,cohort=='holdout');result['routing']={}
        for kind in sorted(set(episodes[e]['kind'] for e in es)):
            ids=[e for e in es if episodes[e]['kind']==kind]
            result['routing'][kind]=dict(n=len(ids),switched=sum(routing[e]['child']!=routing[e]['parent'] for e in ids),
                                        choices={s:dict(Counter(routing[e][s] for e in ids)) for s in STAGES})
        result['by_kind']={k:summarize_rows([r for r in rr if r['kind']==k],False) for k in result['routing']}
        summary[cohort]=result
    summary['measurement']={}
    for s,b in banks.items():
        by_mode={}
        for mode in ('route','exec'):
            rr=[r for r in b.values() if r['mode']==mode]
            by_mode[mode]=dict(calls=len(rr),input_tokens=sum(r['input_tokens'] for r in rr),output_tokens=sum(r['output_tokens'] for r in rr),
                               lengths_at_cap=sum(r['output_tokens']==CAP for r in rr))
            if mode=='exec':by_mode[mode]['outcomes']=dict(sorted(Counter(r['verification']['status'] for r in rr).items()))
        summary['measurement'][s]=by_mode
    return summary,rows,routers

if __name__=='__main__':
    summary,rows,routers=analyze();out=ROOT/'results'/'analysis';out.mkdir(exist_ok=True,parents=True)
    (out/'summary.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n')
    write_csv(out/'paired_results.csv',rows);write_csv(out/'router_scores.csv',routers)
    for c in ('holdout','textbook'):print(c,summary[c]['cells'],summary[c]['fixed'])
