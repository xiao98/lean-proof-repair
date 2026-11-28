"""Recompute the exploratory permutation and nested-budget controls offline."""
import argparse
import collections
import itertools
import json
import math
import statistics
from pathlib import Path

from analyze import paired, csv_out
from followup import ACTIONS, PERMUTATIONS
from run import read_rows, save_json

CELLS = ('S00', 'S10', 'S01', 'S11')


def validated_rows(directory):
    manifest = json.loads((directory/'manifest.json').read_text())
    rows = read_rows(directory/'calls.jsonl')
    expected = manifest.get('expected_calls', manifest.get('expected_backend_calls'))
    if len(rows) != expected or len(rows) != len({r['id'] for r in rows}):
        raise ValueError(f'Incomplete or duplicate {directory} observations')
    return rows


def permutation_choices(calls):
    groups = collections.defaultdict(list)
    for r in calls:
        groups[r['cohort'], r['theorem'], r['kind'], r['detailed']].append(r)
    decisions = {}
    detail = []
    for key, group in sorted(groups.items()):
        mappings = {tuple(r['label_to_action'][k] for k in 'ABC') for r in group}
        if mappings != set(PERMUTATIONS) or len(group) != 6:
            raise ValueError(f'Missing permutation in {key}')
        values = {a: [] for a in ACTIONS}
        for r in group:
            for label, action in r['label_to_action'].items():
                values[action].append(math.log(r['probabilities'][label]))
        scores = {a: math.fsum(values[a])/len(group) for a in ACTIONS}
        best = max(ACTIONS, key=scores.get)
        decisions[key] = best
        detail.append(dict(zip(('cohort', 'theorem', 'kind', 'detailed'), key),
                           route=best, margin=sorted(scores.values())[-1]-sorted(scores.values())[-2],
                           **{a+'_score': scores[a] for a in ACTIONS}))
    return decisions, detail


def report_letters(results, calls, out):
    decisions, detail = permutation_choices(calls)
    csv_out(out/'permutation_decisions.csv', detail)
    summaries = {}
    for cohort in ('controlled', 'transfer'):
        src = validated_rows(results/cohort)
        groups = collections.defaultdict(dict)
        for r in src:
            unit = (r['theorem'], r['kind'], r['replicate'])
            groups[unit][r['component'], r['detailed']] = r
        rows = []
        for (t, k, seed), g in sorted(groups.items()):
            row = {'theorem': t, 'kind': k, 'replicate': seed, 'family': g['select', 0]['family']}
            for r in (0, 1):
                act = decisions[cohort, t, k, r]
                row[f'route{r}'] = act
                for d in (0, 1):
                    row[f'S{r}{d}'] = int(g[act, d]['accepted'])
                    row[f'greedy{r}{d}'] = int(g[g['select', r]['action'], d]['accepted'])
            rows.append(row)
        csv_out(out/f'{cohort}_permutation_panel.csv', rows)
        cases = {(t, k) for t, k, _ in groups}
        local = [r for r in calls if r['cohort'] == cohort]
        counts = {s: sum(r[s] for r in rows) for s in CELLS}
        effects = {label: paired(rows, lambda r, f=f, b=b: r[f]-r[b])
                   for label, f, b in [('selection', 'S10', 'S00'), ('execution', 'S01', 'S00'),
                                       ('selection_with_execution_visible', 'S11', 'S01'),
                                       ('ensemble_minus_greedy_hidden', 'S00', 'greedy00')]}
        effects['interaction'] = paired(rows, lambda r: r['S11']-r['S10']-r['S01']+r['S00'])
        summaries[cohort] = {
            'units': len(rows), 'episodes': len(cases), 'counts': counts,
            'route_switches_episodes': sum(decisions[cohort, t, k, 0] != decisions[cohort, t, k, 1] for t, k in cases),
            'choices_by_episode': {str(d): dict(collections.Counter(decisions[cohort, t, k, d] for t, k in cases))
                                   for d in (0, 1)},
            'choices_by_failure_type': {
                kind: {str(d): dict(collections.Counter(decisions[cohort, t, k, d]
                                                         for t, k in cases if k == kind))
                       for d in (0, 1)}
                for kind in sorted({k for _, k in cases})},
            'median_winning_margin_log_units': statistics.median(r['margin'] for r in detail if r['cohort'] == cohort),
            'option_A_is_largest': sum(max(r['probabilities'], key=r['probabilities'].get) == 'A' for r in local),
            'calls': len(local), 'input_tokens': sum(r['input_tokens'] for r in local),
            'output_tokens': sum(r['output_tokens'] for r in local), 'effects': effects}
    return decisions, summaries


def report_budgets(results, decisions, out):
    calls = validated_rows(results/'budget')
    original = { (r['theorem'], r['kind'], r['detailed']): r['action']
                 for r in validated_rows(results/'transfer') if r['component'] == 'select' }
    obs = {(r['theorem'], r['kind'], r['action'], r['detailed']): r for r in calls}
    episodes = sorted({(t, k) for t, k, _ in original})
    if len(obs) != 6*len(episodes) or len(obs) != len(calls):
        raise ValueError('Missing nested continuations')
    counts, paired_switch, rows = {}, {}, []
    for cap in (48, 192):
        checker = f'check{cap}'
        counts[str(cap)] = {'forced_successes': sum(r[checker]['accepted'] for r in calls),
                            'forced_total': len(calls), 'theorems_with_any_verified': 0}
        for kind in ('greedy', 'permutation'):
            counts[str(cap)][kind] = {s: 0 for s in CELLS}
        for t, k in episodes:
            counts[str(cap)]['theorems_with_any_verified'] += int(any(
                obs[t, k, a, d][checker]['accepted'] for a, d in itertools.product(ACTIONS, (0, 1))))
            for r, d in itertools.product((0, 1), repeat=2):
                for name, a in [('greedy', original[t, k, r]), ('permutation', decisions['transfer', t, k, r])]:
                    val = obs[t, k, a, d][checker]['accepted']
                    counts[str(cap)][name][f'S{r}{d}'] += int(val)
                    rows.append({'theorem': t, 'kind': k, 'budget': cap, 'router': name,
                                 'route_visible': r, 'execution_visible': d, 'action': a, 'verified': int(val)})
    for r in calls:
        change = int(r['check192']['accepted']) - int(r['check48']['accepted'])
        name = {1:'gain', 0:'unchanged', -1:'loss'}[change]
        paired_switch[name] = paired_switch.get(name, 0)+1
    csv_out(out/'nested_budget_panel.csv', rows)
    return {'units': len(episodes), 'counts': counts, 'paired_changes_forced': paired_switch,
            'raw_uses_over_48_tokens': sum(r['output_tokens']>48 for r in calls),
            'long_limit_stops': sum(r['stop_type']=='limit' for r in calls),
            'output_tokens': sum(r['output_tokens'] for r in calls)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results', type=Path, default=Path('results'))
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    decisions, letters = report_letters(args.results, validated_rows(args.results/'letters'), args.out)
    budget = report_budgets(args.results, decisions, args.out)
    save_json(args.out/'summary.json', {'permutation': letters, 'nested_budget': budget})
    print({k:v['counts'] for k,v in letters.items()}, budget['counts'])


if __name__ == '__main__':
    main()
