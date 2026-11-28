"""Check the real prefix preceding each generated error marker in Lean 4.15 core."""
import argparse
import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from design import ROOT,read_lines,sha
from support.checker import check_source
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--lean415',required=True,type=Path);a=p.parse_args()
    binary=a.lean415.resolve();version=subprocess.check_output([str(binary),'--version'],text=True).strip()
    if 'version 4.15.0' not in version:raise ValueError(version)
    os.environ['LEAN_BIN']=str(binary)
    analysis=ROOT/'results/analysis';rows=read_lines(analysis/'post_success_error_comments.jsonl')
    sources={}
    for r in rows:
        if sha(r['source'])!=r['source_hash']:raise ValueError(r['job'])
        sources[r['source_hash']]=r['source']
    def check(k):
        v=check_source(sources[k])
        return k,{a:v[a] for a in ('accepted','status','axioms')}
    with ThreadPoolExecutor(4) as pool:verdict=dict(pool.map(check,sorted(sources)))
    result={'scope':'Only prefixes followed immediately by generated error markers. Same import Lean and axiom checks. This does not reproduce the Mathlib environment. Main counts use 4.19.0 core.',
            'binary_version':version,'source_asset':'https://github.com/leanprover/lean4/releases/download/v4.15.0/lean-4.15.0-linux.tar.zst',
            'asset_sha256':'af71a2569a9f68337de2434829b3008cd8e32c436e9cb6bd8c84a2c2ba3585c9',
            'distinct_prefixes':len(sources),'accepted_prefixes':sum(v['accepted'] for v in verdict.values()),
            'sampled_outputs':len(rows),'outputs_with_accepted_prefixes':sum(verdict[r['source_hash']]['accepted'] for r in rows),'verdicts':verdict}
    (analysis/'feedback_version_check.json').write_text(json.dumps(result,indent=2)+'\n')
    print('4.15 core accepted',result['accepted_prefixes'],'of',len(sources),'distinct error-tagged prefixes')
if __name__=='__main__':main()
