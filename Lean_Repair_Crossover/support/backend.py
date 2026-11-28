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


@contextlib.contextmanager
def start_server(binary, model, log, workers=4):
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0)); port = sock.getsockname()[1]
    url = f'http://127.0.0.1:{port}'
    threads = min(7,os.cpu_count() or 2)
    opts = [str(Path(binary).resolve()),'-m',str(Path(model).resolve()),'--host','127.0.0.1','--port',str(port),
            '-c',str(2048*workers),'-np',str(workers),'-t',str(threads),'-tb',str(threads),'--cache-ram','128','--no-webui']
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

