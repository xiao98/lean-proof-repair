"""Typeset the two research notes from the finished analysis and independent audit."""
import collections
import csv
import json
import re
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1];P=ROOT/'paper'
def read(name):
    return json.loads((ROOT/'results'/name).read_text())
def signed(x,d):
    sign='+' if x>0 else (r'$-$' if x<0 else '')
    return sign+f'{abs(x):.{d}f}'
def fields():
    from subprocess import run
    import sys
    run([sys.executable,str(ROOT/'baseline_comparison.py')],check=True)
    baseline=read('analysis/fixed_vs_selected.json')
    result=read('analysis/summary.json');audit=read('audit/audit.json');cases=read('analysis/paired_diagnostics.json')
    comp=read('analysis/rerun_comparison.json');sensitivity=read('analysis/trailing_comment_sensitivity.json')
    out={}
    for cell,tag in [('PP','P'),('DD','D')]:
        row=baseline['holdout'][cell]['root']
        out[tag+'rootgain']=str(row['gains']);out[tag+'rootloss']=str(row['losses'])
        out[tag+'rootrate']=signed(100*row['rate'],1)
        out[tag+'rootci']='['+', '.join(signed(v*100,1) for v in row['cluster_ci'])+']'
    for co,prefix in [('holdout','H'),('textbook','T')]:
        z=result[co]
        for cell,v in z['cells'].items():out[prefix+cell]=str(v)
        for s,sc in [('parent','P'),('child','D')]:
            for a,v in z['fixed'][s].items():out[prefix+sc+a]=str(v)
        out[prefix+'sw']=str(sum(k['switched'] for k in z['routing'].values()))
        for kind,tab in z['routing'].items():
            for s,sc in [('parent','P'),('child','D')]:
                out[prefix+kind.replace('_','')+sc+'last']=str(tab['choices'][s].get('last',0))
                out[prefix+kind.replace('_','')+sc+'back']=str(tab['n']-tab['choices'][s].get('last',0))
        for name,c in z['contrasts'].items():
            out[prefix+name+'gain']=str(c['changes'].get('1',0))
            out[prefix+name+'loss']=str(c['changes'].get('-1',0))
            out[prefix+name+'net']=signed(c['count'],0)
            out[prefix+name+'rate']=signed(c['rate']*100,1)
            if c['cluster_ci']:out[prefix+name+'ci']='['+', '.join(signed(x*100,1) for x in c['cluster_ci'])+']'
        out[prefix+'informative']=str(cases[co]['verified_switch_upper_bound'])
    for s,sc in [('parent','P'),('child','D')]:
        v=result['measurement'][s]['exec']
        out[sc+'accepted']=str(audit['accepted_calls'][s]);out[sc+'generated']=f"{v['output_tokens']:,}"
        out[sc+'cap']=str(v['lengths_at_cap']);out[sc+'extra']=str(sensitivity['additional_accepted'].get(s,0))
        out[sc+'correctpaired']=str(cases['holdout'][s]['paired_latest_state'].get('stay on viable / retreat on dead',0))
    out['Hfmt']=' / '.join(str(sensitivity['cells']['holdout'][c]) for c in ('PP','DP','PD','DD'))
    out['Tfmt']=' / '.join(str(sensitivity['cells']['textbook'][c]) for c in ('PP','DP','PD','DD'))
    compat=read('analysis/feedback_version_check.json')
    out['xflag']=str(compat['distinct_prefixes']);out['xcompat']=str(compat['accepted_prefixes'])
    out['distinct']=str(audit['unique_generated_sources']);out['cacheold']=str(comp['comparable_calls'])
    out['cachetotal']=str(comp['comparable_decisions']);out['cachesame']=str(comp['same_decision'])
    with (ROOT/'results/analysis/paired_results.csv').open() as f:rows=list(csv.DictReader(f))
    for cell,ch in [('DP','selector'),('PD','executor')]:
        d=collections.Counter()
        for r in rows:
            if r['cohort']=='holdout':d[r['theorem']]+=int(r[cell])-int(r['PP'])
        for tag,test in [('up',lambda x:x>0),('down',lambda x:x<0),('equal',lambda x:x==0)]:
            out[ch+tag]=str(sum(test(v) for v in d.values()))
    out['Twithany']=str(len({r['theorem'] for r in rows if r['cohort']=='textbook' and (int(r['parent_any']) or int(r['child_any']))}))
    costs=read('analysis/replay_cost.json');combined=costs['both_cohorts_cost_only']
    out['costfull']=str(combined['full_bank']['distinct_continuations']);out['costselected']=str(combined['selected_bank']['distinct_continuations'])
    out['costcert']=str(combined['with_dead_end_certificates']['distinct_continuations'])
    out['costprimarypick']=str(costs['holdout']['contrasts']['selector']['certified_budget']['distinct_continuations'])
    marks=[json.loads(l) for l in (ROOT/'results/analysis/post_success_error_comments.jsonl').read_text().splitlines() if l]
    for s,tag in [('parent','P'),('child','D')]:out[tag+'errlater']=str(sum(r['stage']==s and not r['strict'] for r in marks))
    early=read('analysis/verified_stopping.json')
    for co,tag in [('holdout','H'),('textbook','T')]:
        out[tag+'early']=' / '.join(str(early['cohorts'][co]['cells'][c]) for c in ('PP','DP','PD','DD'))
    for s,tag in [('parent','P'),('child','D')]:
        out[tag+'early']=str(early['strict_misses_rescued'][s]);out[tag+'err']=str(early['immediate_model_error_after_a_verified_prefix'][s])
    return out
def update_readme(d):
    p=ROOT/'README.md';source=p.read_text()
    start='<!-- recorded-results -->';end='<!-- end-recorded-results -->'
    if start in source:source=source[:source.index(start)]+source[source.index(end)+len(end):].lstrip('\n')
    rows=['| P | P | {HPP}/48 | {TPP}/12 |','| D | P | {HDP}/48 | {TDP}/12 |',
          '| P | D | {HPD}/48 | {TPD}/12 |','| D | D | {HDD}/48 | {TDD}/12 |']
    lines=[start,'## Recorded single-attempt outcomes','',
           '| Selector | Executor | Authored | Textbook |','|---|---|---:|---:|',*[r.format_map(d) for r in rows],'',
           ('The selector swap had {Hselectorgain} gains and {Hselectorloss} losses on the 48 authored units. '
            'The executor swap had {Hexecutorgain} gains and {Hexecutorloss} losses. '
            'The two selectors changed choices on {Hsw}/24 distinct authored traces.').format_map(d),
           '',end,'','']
    marker='## Read the experiment'
    p.write_text(source.replace(marker,'\n'.join(lines)+marker,1))

def main():
    d=fields();update_readme(d)
    for lang in ('zh','en'):
        template=(P/f'{lang}.tex.in').read_text()
        content=re.sub(r'@@([a-zA-Z0-9]+)@@',lambda m:d[m.group(1)],template)
        if '@@' in content:raise ValueError('Unresolved placeholder')
        (P/f'{lang}.tex').write_text(content)
if __name__=='__main__':main()
