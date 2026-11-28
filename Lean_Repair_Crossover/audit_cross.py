"""Independently recompile accepted sources and all formal held-out certificates."""
import argparse
import concurrent.futures
import json
import os
from collections import defaultdict
from pathlib import Path
from design import ROOT,sha,schedule
from score_cross import STAGES,load_stage
from support import checker
from verification import uncomment

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--lean',required=True,type=Path);a=parser.parse_args()
    os.environ['LEAN_BIN']=str(a.lean.resolve());jobs,_,_=schedule()
    proven={};lookup=defaultdict(list);counts={}
    for stage in STAGES:
        bank,manifest=load_stage(stage,jobs);accepted=0
        for key,row in bank.items():
            if row['mode']!='exec' or not row['verification']['accepted']:continue
            j=jobs[key];suffix,reason=checker.clean_suffix(uncomment(row['raw']))
            if reason or suffix!=row['verification']['suffix']:raise ValueError(key)
            source=checker.source_for(j['declaration'],j['prefix'],suffix);addr=sha(source)
            proven[addr]=source;lookup[addr].append({'stage':stage,'job':key});accepted+=1
        counts[stage]=accepted
    cert=json.loads((ROOT/'data/holdout_certificates.json').read_text())
    truths={f"{c['theorem']}/{c['kind']}":checker.source_for(c['declaration'],c['prefix'],c['suffix']) for c in cert}
    def check_item(x):
        k,src=x;res=checker.check_source(src)
        if not res['accepted']:raise ValueError((k,res))
        return k,res['axioms']
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        cert_axioms=dict(pool.map(check_item,sorted(truths.items())))
        proof_axioms=dict(pool.map(check_item,sorted(proven.items())))
    out=ROOT/'results'/'audit';out.mkdir(exist_ok=True,parents=True)
    proof_index=[dict(sha256=k,axioms=proof_axioms[k],calls=lookup[k],source=proven[k]) for k in sorted(proven)]
    (out/'accepted_index.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in proof_index))
    def collate(d):
        parts=[checker.HEADER]
        for i,k in enumerate(sorted(d)):
            src=d[k].removeprefix(checker.HEADER)
            parts.append(f'\n-- {k}\nnamespace TrialCase{i+1}\n{src}end TrialCase{i+1}\n')
        return ''.join(parts)
    (out/'VerifiedProofs.lean').write_text(collate(proven))
    (out/'Certificates.lean').write_text(collate(truths))
    summary=dict(accepted_calls=counts,unique_generated_sources=len(proven),recompiled=len(proof_axioms),
                 certificates_recompiled=len(cert_axioms),certificates=cert_axioms,allowlist=sorted(checker.STANDARD_AXIOMS))
    (out/'audit.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(counts,'unique',len(proven),'certificates',len(cert_axioms))
if __name__=='__main__':main()
