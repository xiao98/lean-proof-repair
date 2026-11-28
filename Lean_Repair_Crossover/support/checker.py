"""Compile an immutable theorem with a tactic suffix in a fresh Lean process."""
import json
import os
import re
import subprocess
import tempfile
import textwrap
from pathlib import Path


HEADER = 'import Lean\nset_option autoImplicit false\nset_option maxHeartbeats 150000\n'
STANDARD_AXIOMS = {'propext', 'Quot.sound', 'Classical.choice'}
BLOCKED = re.compile(r'(?<!\w)(?:sorry|sorryAx|admit|axiom|unsafe|run_tac|run_elab|elab|macro|syntax|set_option|native_decide|implemented_by|extern|partial|import|theorem|lemma|example|def|initialize|opaque|open|namespace|end|attribute|mutual|command_elab)(?!\w)|[#`«»]|/\*|/\-|\-/')


def clean_suffix(raw):
    source = raw.replace('\r\n', '\n').strip('\n')
    source = textwrap.dedent(source)
    lines = [line.rstrip() for line in source.splitlines() if not line.lstrip().startswith('--')]
    while lines and not lines[0].strip(): lines.pop(0)
    if lines and lines[0].strip() == 'by': lines.pop(0)
    while lines and not lines[-1].strip(): lines.pop()
    suffix = textwrap.dedent('\n'.join(lines)).strip('\n')
    if not suffix.strip(): return None, 'empty'
    if len(suffix) > 4000 or len(lines) > 48 or BLOCKED.search(suffix): return None, 'format_or_restricted_syntax'
    if any(ord(c) < 32 and c not in '\n' for c in suffix): return None, 'control_character'
    return suffix, None


def source_for(declaration, prefix, suffix):
    tactics = '\n'.join([*prefix, suffix])
    return HEADER + declaration + '\n' + textwrap.indent(tactics, '  ') + '\n#print axioms Trial\n'


def check_source(source):
    binary = os.environ.get('LEAN_BIN', 'lean')
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory,'Trial.lean')
        path.write_text(source, encoding='utf-8')
        try:
            p = subprocess.run([binary, '-j1', '--json', str(path)], cwd=directory, text=True,
                               capture_output=True, timeout=16, check=False)
        except subprocess.TimeoutExpired:
            return {'accepted':False,'status':'timeout','messages':[],'axioms':None}
    msgs = []
    for line in p.stdout.splitlines():
        try: d = json.loads(line)
        except ValueError: continue
        msgs.append({k:d[k] for k in ('severity','kind','data','pos') if k in d})
    errors = [d for d in msgs if d['severity']=='error']
    audit = [d['data'] for d in msgs if d.get('severity')=='information' and d['data'].startswith("'Trial' ")]
    axioms = None
    if audit and 'does not depend on any axioms' in audit[-1]: axioms=[]
    elif audit:
        m = re.fullmatch(r"'Trial' depends on axioms: \[(.*?)\]", audit[-1], re.S)
        if m: axioms = [a.strip() for a in m.group(1).split(',') if a.strip()]
    accepted = p.returncode == 0 and not errors and axioms is not None and set(axioms)<=STANDARD_AXIOMS
    return {'accepted':accepted,'status':('accepted' if accepted else 'lean_error' if errors else 'audit_error'),
            'messages':msgs,'axioms':axioms}


def verify(declaration, prefix, raw):
    suffix, reason = clean_suffix(raw)
    if reason: return {'accepted':False,'status':reason,'axioms':None,'suffix':None,'messages':[]}
    return {'suffix':suffix, **check_source(source_for(declaration,prefix,suffix))}


def snapshot(declaration, prefix):
    result = check_source(source_for(declaration,prefix,'trace_state'))
    states=[m['data'] for m in result['messages'] if m.get('kind')=='trace']
    errors=[m for m in result['messages'] if m.get('severity')=='error']
    if len(states)!=1 or not errors or any('unsolved goals' not in e['data'] for e in errors):
        raise ValueError(f'Invalid checkpoint: {prefix}, {result}')
    return {'prefix':prefix, 'state':states[0]}
