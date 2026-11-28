"""Derive the logged states and original error messages from Lean itself."""
import argparse
import concurrent.futures
import json
from pathlib import Path
from study.cases import cases
from study.checker import snapshot, verify


def prepare(case):
    decl = case['declaration']
    if not verify(decl,[], '\n'.join(case['reference']))['accepted']:
        raise ValueError(f"Reference did not verify: {case['theorem']}")
    first = next(iter(case['traces'].values()))[:1]
    root, middle = snapshot(decl,[]), snapshot(decl,first)
    episodes = []
    for kind,prefix in case['traces'].items():
        last = snapshot(decl,prefix)
        rejected = verify(decl,prefix,case['rejected'])
        errors = [m['data'] for m in rejected['messages'] if m['severity']=='error']
        if rejected['accepted'] or not errors: raise ValueError(f'Expected a rejected step: {prefix}')
        episodes.append({'theorem':case['theorem'], 'family':case['family'], 'kind':kind,
                         'declaration':decl, 'rejected':case['rejected'], 'diagnostic':'\n'.join(errors),
                         'actions':{'root':root, 'branch':middle, 'last':last}})
    return episodes


if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('--out',default='data/episodes.jsonl'); args=ap.parse_args()
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        episodes=[row for rows in pool.map(prepare,cases()) for row in rows]
    path=Path(args.out); path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in episodes),encoding='utf-8')
    print(f'{len(cases())} reference proofs verified, {len(episodes)} paired failed attempts replayed')
