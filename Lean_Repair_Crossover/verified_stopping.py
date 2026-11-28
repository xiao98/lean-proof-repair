"""Secondary replay: stop at the earliest complete, Lean-verified output line."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
import re
from pathlib import Path
from design import ROOT,schedule,sha
from score_cross import STAGES,CELLS,load_stage,summarize_rows
from support import checker
from verification import uncomment

def candidates(job,record):
    """Observed newline boundaries only. Include strict output as a fallback."""
    raw=record['raw'];last=0;seen=set()
    for i,line in enumerate(raw.splitlines(keepends=True),1):
        last+=len(line)
        if not line.endswith('\n'):continue
        try:clean=uncomment(raw[:last])
        except ValueError:continue
        suffix,reason=checker.clean_suffix(clean)
        if reason:continue
        source=checker.source_for(job['declaration'],job['prefix'],suffix);key=sha(source)
        if key not in seen:
            seen.add(key);yield i,key,source
    if record['verification']['accepted']:
        src=checker.source_for(job['declaration'],job['prefix'],record['verification']['suffix']);k=sha(src)
        if k not in seen:yield len(raw.splitlines()),k,src

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--lean',required=True,type=Path);a=p.parse_args()
    os.environ['LEAN_BIN']=str(a.lean.resolve())
    jobs,episodes,units=schedule();banks={s:load_stage(s,jobs)[0] for s in STAGES}
    outputs={};sources={}
    for s,b in banks.items():
        for k,r in b.items():
            if r['mode']!='exec':continue
            options=[]
            for line,h,src in candidates(jobs[k],r):
                options.append((line,h))
                if sources.setdefault(h,src)!=src:raise ValueError('Hash collision')
            outputs[s,k]=options
    def one(item):
        h,src=item;result=checker.check_source(src)
        return h,dict(accepted=result['accepted'],status=result['status'],axioms=result['axioms'])
    with ThreadPoolExecutor(4) as pool:verified=dict(pool.map(one,sorted(sources.items())))
    first={};extra=Counter();total=Counter();witnesses={}
    for (s,k),options in outputs.items():
        first[s,k]=next(((line,h) for line,h in options if verified[h]['accepted']),None)
        strict=banks[s][k]['verification']['accepted']
        if strict and not first[s,k]:raise ValueError('A strict success failed independent replay: '+k)
        if first[s,k]:
            total[s]+=1
            if not strict:
                extra[s]+=1;_,h=first[s,k];witnesses[h]=sources[h]
    reported_errors=[]
    error_header=re.compile(r'^\s*/-\s*<feedback>\s*(?:--\s*)?type\s*:\s*error\b',re.I)
    for (s,k),earliest in first.items():
        if earliest is None:continue
        n,h=earliest;raw=banks[s][k]['raw']
        remainder=''.join(raw.splitlines(keepends=True)[n:])
        if error_header.match(remainder):
            comment=remainder.split('</feedback>',1)[0][:1200].strip()
            reported_errors.append(dict(stage=s,job=k,line=n,source_hash=h,source=sources[h],
                                        strict=banks[s][k]['verification']['accepted'],model_comment=comment))
    with ThreadPoolExecutor(4) as pool:rechecked=dict(pool.map(one,sorted(witnesses.items())))
    if not all(v['accepted'] for v in rechecked.values()):raise ValueError('A supplementary proof failed recheck')
    from score_cross import choose
    rows=[]
    for u in units:
        e=episodes[u['episode']];picks={s:choose(e,banks[s])[0] for s in STAGES}
        r={'theorem':e['theorem'],'kind':e['kind'],'cohort':e['cohort'],'rep':u['rep']}
        for s in STAGES:
            for act,k in u['forced'].items():r[f'{s}_{act}']=int(bool(first[s,k]))
            r[f'{s}_any']=int(any(r[f'{s}_{act}'] for act in u['forced']))
            if e['kind']=='dead_end' and r[f'{s}_last']:raise ValueError('Contradicted branch certificate')
        for c,(s,t) in CELLS.items():r[c]=r[f'{t}_{picks[s]}']
        rows.append(r)
    summary=dict(scope='Secondary offline proof-prefix replay, same generated output bank. See paper/verification_stopping.md.',
                 unique_checker_inputs=len(sources),normalized_candidates=sum(map(len,outputs.values())),
                 accepted_calls={s:total[s] for s in STAGES},strict_misses_rescued={s:extra[s] for s in STAGES},
                 recompiled_distinct_additional_witnesses=len(rechecked),
                 immediate_model_error_after_a_verified_prefix={s:sum(r['stage']==s for r in reported_errors) for s in STAGES},
                 verifier_timeouts=sum(v['status']=='timeout' for v in verified.values()),
                 cohorts={co:summarize_rows([r for r in rows if r['cohort']==co],co=='holdout') for co in ('holdout','textbook')})
    out=ROOT/'results/analysis';audit=ROOT/'results/audit'
    (out/'verified_stopping.json').write_text(json.dumps(summary,indent=2)+'\n')
    (out/'verified_stopping_calls.jsonl').write_text(''.join(json.dumps(dict(stage=s,job_id=k,strict=banks[s][k]['verification']['accepted'],
          earliest_passing=first[s,k],candidates=[dict(line=n,source_hash=h,**verified[h]) for n,h in opts]))+'\n' for (s,k),opts in sorted(outputs.items())))
    (out/'post_success_error_comments.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in reported_errors))
    (audit/'early_proofs.jsonl').write_text(''.join(json.dumps(dict(sha256=h,source=witnesses[h],axioms=rechecked[h]['axioms']),ensure_ascii=False)+'\n' for h in sorted(witnesses)))
    print('Early verifiable completions',dict(extra),'distinct tests',len(sources),flush=True)
if __name__=='__main__':main()
