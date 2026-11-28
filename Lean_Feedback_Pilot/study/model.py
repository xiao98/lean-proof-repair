"""Frozen local GGUF, paired token-matched diagnostic interventions."""
import contextlib
import functools
import hashlib
import itertools
import json
import os
import random
import socket
import subprocess
import time
import textwrap
import urllib.error
import urllib.request
from pathlib import Path


SLOT = 64
EXEC_LIMIT = 48
SYSTEM = 'You are a Lean 4 proof assistant. Use only Lean 4 core tactics and the local hypotheses. Follow the requested output format.'
CHAT_OPEN = '<|im_start|>system\n' + SYSTEM + '<|im_end|>\n<|im_start|>user\n'
CHAT_ANSWER = '<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n'


def stable_seed(*parts):
    value = '|'.join(map(str,parts)).encode()
    return int.from_bytes(hashlib.sha256(value).digest()[:4],'big') % (2**31-1)


@contextlib.contextmanager
def start_server(binary, model, log, workers=4):
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0)); port = sock.getsockname()[1]
    url = f'http://127.0.0.1:{port}'
    threads = min(7,os.cpu_count() or 2)
    opts = [str(Path(binary).resolve()),'-m',str(Path(model).resolve()),'--host','127.0.0.1','--port',str(port),
            '-c',str(2048*workers),'-np',str(workers),'-t',str(threads),'-tb',str(threads),'--no-webui']
    with open(log,'w',encoding='utf-8') as out, subprocess.Popen(opts,stdout=out,stderr=subprocess.STDOUT) as proc:
        try:
            client = Model(url)
            for _ in range(120):
                if proc.poll() is not None: raise RuntimeError(f'Model server exited. See {log}.')
                try:
                    if client.call('/health',timeout=1).get('status')=='ok':break
                except (OSError,ValueError):pass
                time.sleep(.5)
            else: raise RuntimeError(f'Model server startup timed out. See {log}.')
            yield client
        finally:
            proc.terminate()
            try: proc.wait(timeout=6)
            except subprocess.TimeoutExpired: proc.kill();proc.wait()


class Model:
    def __init__(self,url):
        self.url=url.rstrip('/')
        self.http=urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def call(self,path,payload=None,timeout=240):
        body=None if payload is None else json.dumps(payload).encode()
        req=urllib.request.Request(self.url+path,data=body,headers={'Content-Type':'application/json'})
        with self.http.open(req,timeout=timeout) as response: return json.load(response)

    @functools.lru_cache(maxsize=8192)
    def tokens(self,text):
        return tuple(self.call('/tokenize',{'content':text,'add_special':False,'parse_special':True})['tokens'])

    def with_diagnostic(self,before,diagnostic,visible,after):
        neutral=self.tokens(' .')
        if len(neutral)!=1: raise ValueError('Neutral padding must be exactly one token')
        payload=list(self.tokens(diagnostic)[:SLOT]) if visible else []
        return [*self.tokens(CHAT_OPEN+before+'\nCompiler message (fixed length):\n'),
                *payload,*neutral*(SLOT-len(payload)),*self.tokens('\n'+after)]

    def generate(self,prompt,seed,limit,grammar=None):
        request={'prompt':prompt,'n_predict':limit,'seed':seed,'temperature':0.0 if grammar else 0.4,
                 'top_p':0.95,'top_k':40,'repeat_penalty':1.0,'cache_prompt':True,'stream':False,
                 'stop':['```','<|im_end|>']}
        if grammar:request['grammar']=grammar
        d=self.call('/completion',request)
        n=d['tokens_predicted']
        if not (0<=n<=limit): raise ValueError(f'Unexpected generation length {n}')
        return {'raw':d['content'],'input_tokens':len(prompt),'output_tokens':n,'seed':seed,
                'prompt_sha256':hashlib.sha256(json.dumps(prompt,separators=(',',':')).encode()).hexdigest(),
                'stop_type':d.get('stop_type'), 'truncated':d.get('truncated',False)}


def ordering(e):
    # All six permutations occur four times among the 24 theorems; both failures
    # of one theorem have identical option positions.
    orders=list(itertools.permutations(('last','branch','root')))*4
    random.Random(190193).shuffle(orders)
    idx=int(e['theorem'][1:])-1
    return dict(zip('ABC',orders[idx%len(orders)]))


def render_state(a):
    return 'Accepted tactics:\n'+('\n'.join(a['prefix']) or '(none)')+'\nCurrent proof state:\n'+a['state']


def route(model,e,visible,seed):
    options=ordering(e)
    before=('One tactic failed. Choose where to resume to finish the original theorem within a short budget. '
            'Choose the position with the most promising remaining proof. All three are legal saved states.\n'
            +e['declaration']+'\nLast rejected tactic: '+e['rejected']+'\n'
            +'\n'.join(f'Option {k}\n'+render_state(e['actions'][name]) for k,name in options.items()))
    after='Return exactly one option letter: A, B, or C.'+CHAT_ANSWER
    prompt=model.with_diagnostic(before,e['diagnostic'],visible,after)
    out=model.generate(prompt,seed,1,'root ::= "A" | "B" | "C"')
    key=out['raw'].strip()
    if key not in options:raise ValueError(f'Invalid selector output {key!r}')
    return {**out,'action':options[key], 'option_order':options}


def execute(model,e,action,visible,seed):
    before=('The last proof attempt failed. Complete the original theorem from the saved state below. '
            'Write only the remaining Lean tactic lines inside the open code fence. '
            'Do not repeat the declaration or tactics already executed. No sorry or admit.\n'
            +e['declaration']+'\n'+render_state(e['actions'][action])+'\nLast rejected tactic in the original attempt: '+e['rejected'])
    # The checkpoint was trained to generate complete Lean files. Prefill the immutable
    # declaration and every already accepted line, so it only has to generate a suffix.
    partial='\n'.join([e['declaration'],*('  '+line for line in e['actions'][action]['prefix'])])
    after='Finish this Lean 4 proof and close the code fence.'+CHAT_ANSWER+'```lean4\nimport Lean\n\n'+partial+'\n'
    prompt=model.with_diagnostic(before,e['diagnostic'],visible,after)
    out=model.generate(prompt,seed,EXEC_LIMIT)
    return {**out, 'tactic_text':textwrap.dedent(out['raw'])}
