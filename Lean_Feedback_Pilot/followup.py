"""Post-hoc diagnostics for the letter preference and the verification floor.

The router analysis uses one token-probability vector for each of the six label
assignments. The budget analysis checks nested prefixes of a single generated
continuation. Both reuse the frozen main experiment's prompts and proof checker.
"""
import argparse
import concurrent.futures
import fcntl
import hashlib
import itertools
import json
import math
import os
import random
import re
import shutil
from pathlib import Path

from run import WEIGHT_SHA, digest, read_rows, recover_log, save_json
from study.checker import verify
from study.model import execute, ordering, route, stable_seed, start_server

ROOT = Path(__file__).resolve().parent
ACTIONS = ('root', 'branch', 'last')
PERMUTATIONS = tuple(itertools.permutations(ACTIONS))
DECODE_SEED = 20261130


def prompt_hash(prompt):
    return hashlib.sha256(json.dumps(prompt, separators=(',', ':')).encode()).hexdigest()


class ScoreLetters:
    def __init__(self, client, episode, assignment):
        self.client = client
        self.original_order = ordering(episode)
        self.assignment = assignment

    def with_diagnostic(self, before, diagnostic, visible, after):
        parts = re.split(r'(?m)^Option ([ABC])\n', before)
        if len(parts) != 7 or parts[1::2] != list('ABC'):
            raise ValueError('Frozen routing template changed')
        descriptions = {self.original_order[label]: value.removesuffix('\n')
                        for label, value in zip(parts[1::2], parts[2::2])}

        def render(assignment):
            return parts[0] + '\n'.join(f'Option {k}\n{descriptions[a]}'
                                       for k, a in zip('ABC', assignment))

        if render(self.original_order.values()) != before:
            raise ValueError('Cannot reconstruct the original prompt')
        return self.client.with_diagnostic(render(self.assignment), diagnostic, visible, after)

    def generate(self, prompt, seed, limit, grammar):
        result = self.client.call('/completion', {
            'prompt': prompt, 'n_predict': limit, 'seed': seed, 'grammar': grammar,
            'temperature': 1.0, 'top_k': 0, 'top_p': 1.0, 'min_p': 0.0, 'repeat_penalty': 1.0,
            'n_probs': 3, 'post_sampling_probs': True, 'cache_prompt': True})
        top = result['completion_probabilities'][0]['top_probs']
        probabilities = {x['token']: x['prob'] for x in top}
        if (set(probabilities) != set('ABC') or min(probabilities.values()) <= 0
                or not math.isclose(sum(probabilities.values()), 1, abs_tol=2e-6)
                or result['tokens_predicted'] != 1 or result['truncated']):
            raise ValueError(f'Incomplete three-letter distribution at {prompt_hash(prompt)}: {probabilities}')
        return {'raw': result['content'], 'probabilities': probabilities,
                'prompt_sha256': prompt_hash(prompt), 'input_tokens': len(prompt), 'output_tokens': 1}


class NestedBudget:
    def __init__(self, client):
        self.client = client

    def with_diagnostic(self, *args):
        return self.client.with_diagnostic(*args)

    def generate(self, prompt, seed, limit):
        if limit != 48:
            raise ValueError('Primary budget changed')
        result = self.client.call('/completion', {
            'prompt': prompt, 'n_predict': 192, 'seed': seed, 'temperature': 0.4,
            'top_p': 0.95, 'top_k': 40, 'repeat_penalty': 1.0, 'cache_prompt': True,
            'return_tokens': True, 'stop': ['```', '<|im_end|>']})
        count = result['tokens_predicted']
        if not (0 <= count <= 192) or result['truncated']:
            raise ValueError('Unexpected long completion length')
        text = result['content']
        first = text
        ids = result['tokens']
        if count > 48:
            if len(ids) < 48:
                raise ValueError('Missing token ids for the prefix comparison')
            first = self.client.call('/detokenize', {'tokens': ids[:48]})['content']
            # Stop strings are not part of proof source.
            for stop in ('```', '<|im_end|>'):
                first = first.split(stop)[0]
            if not text.startswith(first) and not text.startswith(first.rstrip('\ufffd')):
                raise ValueError('48-token detokenization does not match the long raw generation')
        return {'raw': text, 'first48': first, 'token_ids': ids,
                'prompt_sha256': prompt_hash(prompt), 'input_tokens': len(prompt),
                'output_tokens': count, 'stop_type': result['stop_type'], 'seed': seed}


def episode_paths():
    return {'controlled': ROOT/'data/episodes.jsonl',
            'transfer': ROOT/'results/discovery/eligible.jsonl'}


def make_jobs(study):
    jobs = {}
    for cohort, path in episode_paths().items():
        if study == 'budget' and cohort != 'transfer':
            continue
        for e in read_rows(path):
            for d in (0, 1):
                choices = enumerate(PERMUTATIONS) if study == 'letters' else enumerate(ACTIONS)
                for i, choice in choices:
                    rid = f"{cohort}/{e['theorem']}/{e['kind']}/{d}/{i}"
                    jobs[rid] = (rid, cohort, e, d, choice)
    return jobs


def one(study, client, job):
    rid, cohort, e, d, choice = job
    row = {'id': rid, 'cohort': cohort, 'theorem': e['theorem'], 'kind': e['kind'], 'detailed': d}
    if study == 'letters':
        adapter = ScoreLetters(client, e, choice)
        value = route(adapter, e, d, stable_seed(DECODE_SEED, e['theorem'], 'letters'))
        row.update({k: value[k] for k in ('raw', 'input_tokens', 'output_tokens', 'prompt_sha256', 'probabilities')})
        row['label_to_action'] = dict(zip('ABC', choice))
    else:
        response = execute(NestedBudget(client), e, choice, d, stable_seed(DECODE_SEED, e['theorem'], choice))
        row.update({k: v for k, v in response.items() if k != 'tactic_text'})
        row['action'] = choice
        for budget, raw in [(48, row['first48']), (192, row['raw'])]:
            checked = verify(e['declaration'], e['actions'][choice]['prefix'], raw)
            row[f'check{budget}'] = checked
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('study', choices=['budget', 'letters'])
    parser.add_argument('--server', required=True)
    parser.add_argument('--model', required=True)
    parser.add_argument('--lean', default='lean')
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    os.environ['LEAN_BIN'] = str(Path(shutil.which(args.lean) or args.lean).resolve())
    if digest(args.model) != WEIGHT_SHA:
        raise ValueError('Frozen model hash differs')
    jobs = make_jobs(args.study)
    manifest = {'status': 'exploratory follow-up fixed after primary results', 'study': args.study,
                'expected_calls': len(jobs), 'source_sha256': digest(__file__),
                'episode_sha256': {c: digest(p) for c, p in episode_paths().items()},
                'model_sha256': WEIGHT_SHA, 'server_sha256': digest(args.server),
                'lean_sha256': digest(os.environ['LEAN_BIN']), 'replicate': DECODE_SEED,
                'workers': args.workers, 'budget_caps': [48, 192],
                'router_rule': 'mean log probability across all 6 label-to-action assignments, semantic tie order root, branch, last'}
    baseline_driver = ROOT/'results/provenance/followup_initial.py'
    with (args.out/'.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        mf = args.out/'manifest.json'
        path = args.out/'calls.jsonl'
        prev = recover_log(path)
        keys = {r['id'] for r in prev}
        if mf.exists():
            old = json.loads(mf.read_text())
            initial = old.get('initial_driver')
            if old['source_sha256'] != manifest['source_sha256']:
                if not baseline_driver.is_file() or old['source_sha256'] != digest(baseline_driver):
                    raise ValueError('Follow-up source changed unexpectedly')
                initial = {'sha256': old['source_sha256'], 'retained_ids': sorted(keys)}
            if {k:v for k,v in old.items() if k not in ('source_sha256','initial_driver')} != {
                    k:v for k,v in manifest.items() if k != 'source_sha256'}:
                raise ValueError('Follow-up settings changed')
            if initial:
                manifest['initial_driver'] = initial
        save_json(mf, manifest)
        if len(keys) != len(prev) or not keys <= jobs.keys():
            raise ValueError('Duplicate or unexpected records')
        todo = [job for rid, job in jobs.items() if rid not in keys]
        if not todo:
            return
        if args.study == 'letters':
            # Consecutive label assignments on one theorem share most input tokens.
            todo.sort(key=lambda job: (job[1],job[2]['theorem'],job[2]['kind'],tuple(job[4]),job[3]))
        else:
            random.Random(261127).shuffle(todo)
        with start_server(args.server, args.model, args.out/'server.log', args.workers) as client:
            with path.open('a', encoding='utf8') as log, concurrent.futures.ThreadPoolExecutor(args.workers) as work:
                n = len(prev)
                for attempt in range(3):
                    futures = {work.submit(one, args.study, client, job): job for job in todo}
                    failed = []
                    for future in concurrent.futures.as_completed(futures):
                        job = futures[future]
                        try:
                            result = future.result()
                        except Exception as error:
                            print(f'{args.study} {job[0]} attempt {attempt+1}: {error!r}', flush=True)
                            failed.append(job)
                            continue
                        log.write(json.dumps(result, ensure_ascii=False)+'\n')
                        log.flush()
                        n += 1
                        if n % 36 == 0 or n == len(jobs):
                            print(f'{args.study} {n}/{len(jobs)}', flush=True)
                    if not failed:
                        break
                    todo = failed
                else:
                    raise RuntimeError(f'{len(todo)} jobs still failed after three attempts')


if __name__ == '__main__':
    main()
