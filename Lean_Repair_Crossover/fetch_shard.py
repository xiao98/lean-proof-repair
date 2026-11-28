"""Resumable range download of a pinned public checkpoint, verified against its SHA-256."""
import argparse,concurrent.futures,hashlib,json,os,time,urllib.request
from pathlib import Path

REPOS={'parent':('VladShash/qwen3-4b-feedback-with-repair','deabeb602936476d1fb8c96ec8f4c8d953754e39'),
       'child':('VladShash/qwen3-4b-feedback-with-repair-distilled','a5767ddda995723e5b9d34226977018827af2efd')}
FILES=('config.json','model.safetensors.index.json','tokenizer.json','tokenizer_config.json','generation_config.json','README.md')
BLOCK=32*1024**2

def digest(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def get(url, headers=None, timeout=90):
    for i in range(6):
        try:return urllib.request.urlopen(urllib.request.Request(url,headers=headers or {}),timeout=timeout)
        except OSError:
            if i==5:raise
            time.sleep(min(2**i,8))

def metadata(role,root):
    repo,rev=REPOS[role];folder=root/role;folder.mkdir(parents=True,exist_ok=True)
    def grab(name):
        p=folder/name
        if p.exists():return
        url=(f'https://huggingface.co/api/models/{repo}/revision/{rev}?blobs=true' if name=='repo.json' else f'https://huggingface.co/{repo}/resolve/{rev}/{name}')
        with get(url) as r:b=r.read()
        t=folder/(name+'.'+str(os.getpid())+'.tmp');t.write_bytes(b);t.replace(p)
    with concurrent.futures.ThreadPoolExecutor(7) as ex:list(ex.map(grab,['repo.json',*FILES]))
    info=json.loads((folder/'repo.json').read_text())
    if info['sha']!=rev:raise ValueError('Wrong source revision')
    return info

def fetch(role,shard,root):
    repo,rev=REPOS[role];info=metadata(role,root);fn=f'model-{shard:05}-of-00002.safetensors'
    entry=next(r for r in info['siblings'] if r['rfilename']==fn)
    size=entry['size'];sha=entry['lfs']['sha256'];p=root/role/fn
    if p.is_file() and p.stat().st_size==size and digest(p)==sha:return p
    tmp=p.with_suffix('.partial');progress=p.with_suffix('.ranges')
    if not tmp.exists():progress.unlink(missing_ok=True)
    done=set(map(int,progress.read_text().split())) if progress.exists() else set()
    fd=os.open(tmp,os.O_CREAT|os.O_RDWR,0o600);os.ftruncate(fd,size)
    count=(size+BLOCK-1)//BLOCK
    def part(i):
        start=i*BLOCK;end=min(size,(i+1)*BLOCK)-1
        for retry in range(6):
            try:
                url=f'https://huggingface.co/{repo}/resolve/{rev}/{fn}?range_start={start}&range_end={end}'
                with get(url,{'Range':f'bytes={start}-{end}'}) as r:
                    if r.status!=206 or r.headers.get('Content-Range')!=f'bytes {start}-{end}/{size}':raise IOError('Range mismatch')
                    j=start
                    while j<=end:
                        b=r.read(min(end-j+1,2*1024**2))
                        if not b or os.pwrite(fd,b,j)!=len(b):raise IOError('Incomplete write')
                        j+=len(b)
                return i
            except OSError:
                if retry==5:raise
                time.sleep(2**retry)
    try:
        with concurrent.futures.ThreadPoolExecutor(12) as ex,progress.open('a') as log:
            fut=[ex.submit(part,i) for i in range(count) if i not in done]
            for f in concurrent.futures.as_completed(fut):
                i=f.result();log.write(str(i)+'\n');log.flush();done.add(i)
                if len(done)%32==0 or len(done)==count:print(role,shard,len(done),count,flush=True)
        os.fsync(fd)
    finally:os.close(fd)
    if digest(tmp)!=sha:
        progress.unlink(missing_ok=True);raise ValueError('Wrong shard hash')
    tmp.replace(p);progress.unlink(missing_ok=True);return p

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('role',choices=REPOS);a.add_argument('shard',type=int);a.add_argument('--root',type=Path,required=True)
    arg=a.parse_args();print(fetch(arg.role,arg.shard,arg.root),flush=True)
