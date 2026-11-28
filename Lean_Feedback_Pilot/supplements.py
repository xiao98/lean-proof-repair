"""Clean restarts and controlled option-presentation interventions."""
import argparse
import concurrent.futures
import json
import os
import random
import re
import shutil
from pathlib import Path
from run import WEIGHT_SHA, digest, read_rows, recover_log, save_json
from study.checker import verify
from study.model import CHAT_ANSWER, CHAT_OPEN, EXEC_LIMIT, ordering, route, stable_seed, start_server


PRIMARY_SEEDS = (20261126, 20261127, 20261128)
ROTATED_LABEL = {'A':'B', 'B':'C', 'C':'A'}


class Presentation:
    """Change exactly the requested characters or row order in the existing selector prompt."""
    def __init__(self, client, mode):
        self.client = client
        self.mode = mode

    def generate(self, *args, **kwargs):
        return self.client.generate(*args, **kwargs)

    def with_diagnostic(self, before, diagnostic, visible, after):
        tokens = re.split(r'(?m)^Option ([ABC])\n', before)
        if len(tokens) != 7 or tokens[1::2] != list('ABC'):
            raise ValueError('Selector option structure changed')
        header = tokens[0]
        descriptions = dict(zip(tokens[1::2], [t.removesuffix('\n') for t in tokens[2::2]]))

        def render(order, labels):
            return header + '\n'.join(f'Option {labels[k]}\n{descriptions[k]}' for k in order)

        original = {k:k for k in 'ABC'}
        if render('ABC', original) != before:
            raise ValueError('Unchanged selector prompt did not round-trip exactly')
        if self.mode == 'rename_letters':
            changed = render('ABC', ROTATED_LABEL)
        elif self.mode == 'move_rows':
            changed = render('BCA', original)
        else:
            raise ValueError(self.mode)
        return self.client.with_diagnostic(changed, diagnostic, visible, after)


def clean_restart(client, episode, replicate):
    decl = episode['declaration']
    before = ('Complete this Lean 4 theorem with a proof. Use the local hypotheses and core Lean tactics. '
              'Return Lean code in the open code fence.\n' + decl + '\nInitial proof state:\n'
              + episode['actions']['root']['state'])
    prompt = CHAT_OPEN + before + CHAT_ANSWER + '```lean4\nimport Lean\n\n' + decl + '\n'
    result = client.generate(list(client.tokens(prompt)), stable_seed(replicate, episode['theorem'], 'root'), EXEC_LIMIT)
    checked = verify(decl, [], result['raw'])
    return {**result, **checked}


def one(client, item):
    key, episode, mode, replicate = item
    if mode == 'clean_restart':
        result = clean_restart(client, episode, replicate)
    else:
        seed = stable_seed(replicate, episode['theorem'], 'select')
        result = route(Presentation(client, mode), episode, True, seed)
        base = ordering(episode)
        if mode == 'rename_letters':
            order = [(ROTATED_LABEL[k], base[k]) for k in 'ABC']
        else:
            order = [(k, base[k]) for k in 'BCA']
        result['display_order'] = order
        result['option_order'] = dict(order)
        result['action'] = dict(order)[result['raw'].strip()]
    return {'id':key, 'theorem':episode['theorem'], 'kind':('fresh' if mode=='clean_restart' else episode['kind']),
            'family':episode['family'], 'mode':mode, 'replicate':replicate, **result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--server', required=True); parser.add_argument('--model', required=True)
    parser.add_argument('--lean',default='lean'); parser.add_argument('--episodes',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True); parser.add_argument('--workers',type=int,default=4)
    args = parser.parse_args()
    os.environ['LEAN_BIN'] = str(Path(shutil.which(args.lean) or args.lean).resolve())
    if digest(args.model) != WEIGHT_SHA: raise SystemExit('Model hash mismatch.')
    episodes = read_rows(args.episodes)
    tasks = []
    for e in episodes:
        if e['kind'] == 'reachable':
            for seed in PRIMARY_SEEDS:
                tasks.append((f"{e['theorem']}/clean/{seed}", e, 'clean_restart', seed))
        for mode in ('rename_letters', 'move_rows'):
            tasks.append((f"{e['theorem']}/{e['kind']}/{mode}", e, mode, PRIMARY_SEEDS[0]))
    random.Random(190193).shuffle(tasks)
    args.out.mkdir(parents=True, exist_ok=True)
    mp = args.out/'supplement_manifest.json'
    manifest = {'weights_sha256':WEIGHT_SHA, 'episode_sha256':digest(args.episodes),
                'source_sha256':digest(__file__), 'primary_seeds':PRIMARY_SEEDS, 'tasks':len(tasks)}
    if mp.exists() and json.loads(mp.read_text()) != json.loads(json.dumps(manifest)):
        raise ValueError('Manifest conflict in the supplemental run')
    save_json(mp, manifest)
    path = args.out/'calls.jsonl'
    old = recover_log(path)
    done = {r['id'] for r in old}
    if len(done)!=len(old) or not done<={x[0] for x in tasks}:raise ValueError('Unexpected supplemental records')
    remaining = [t for t in tasks if t[0] not in done]
    if not remaining: return
    with start_server(args.server,args.model,args.out/'server.log',args.workers) as client, path.open('a') as log:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = [pool.submit(one,client,t) for t in remaining]
            for f in concurrent.futures.as_completed(futures):
                row = f.result(); log.write(json.dumps(row,ensure_ascii=False)+'\n'); log.flush()
                done.add(row['id'])
                if len(done)%24==0 or len(done)==len(tasks):print(f'{len(done)}/{len(tasks)} supplemental calls',flush=True)


if __name__ == '__main__': main()
