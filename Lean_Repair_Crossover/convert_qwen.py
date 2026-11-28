"""Loss-checked converter for the two pinned Qwen3 checkpoints; use a scratch cache for source shards."""
import argparse,ctypes,hashlib,json,math,struct,time
from pathlib import Path
import numpy as np
import gguf
from fetch_shard import REPOS, metadata, fetch, get, digest


def header(path,repo,rev):
    def decode(buf):
        n=struct.unpack('<Q',buf[:8])[0]
        if not 0<n<131064:raise ValueError('Header length outside the anticipated range')
        keys=json.loads(buf[8:8+n]);keys.pop('__metadata__',None);return 8+n,keys
    for p in (path,path.with_suffix('.partial')):
        if p.exists():
            with p.open('rb') as f:data=f.read(131072)
            try:return decode(data)
            except ValueError:pass
    with get(f'https://huggingface.co/{repo}/resolve/{rev}/{path.name}?header_only=131072',{'Range':'bytes=0-131071'}) as r:
        return decode(r.read(131072))


def vocabulary(w,folder,c):
    tk=json.loads((folder/'tokenizer.json').read_text());tc=json.loads((folder/'tokenizer_config.json').read_text())
    n=c['vocab_size'];names=[f'[PAD{i}]' for i in range(n)];types=[gguf.TokenType.UNUSED]*n
    for s,i in tk['model']['vocab'].items():names[i]=s;types[i]=gguf.TokenType.NORMAL
    for x in tk['added_tokens']:
        i=x['id'];names[i]=x['content'];types[i]=gguf.TokenType.CONTROL if x['special'] else gguf.TokenType.USER_DEFINED
    if names[c['eos_token_id']]!=tc['eos_token'] or tc['add_bos_token']:raise ValueError('Unexpected tokenizer')
    w.add_tokenizer_model('gpt2');w.add_tokenizer_pre('qwen2');w.add_token_list(names);w.add_token_types(types)
    w.add_token_merges([' '.join(parts) for parts in tk['model']['merges']])
    w.add_eos_token_id(c['eos_token_id']);w.add_pad_token_id(c['pad_token_id']);w.add_add_bos_token(False);w.add_add_eos_token(False)


def f32(bf16):
    return (bf16.astype(np.uint32)<<16).view(np.float32)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('role',choices=REPOS);parser.add_argument('--root',required=True,type=Path)
    parser.add_argument('--out',required=True,type=Path);parser.add_argument('--report',required=True,type=Path)
    parser.add_argument('--libdir',required=True,type=Path);parser.add_argument('--download-running',action='store_true')
    parser.add_argument('--discard-source-cache',action='store_true')
    a=parser.parse_args();repo,rev=REPOS[a.role];info=metadata(a.role,a.root)
    folder=a.root/a.role;c=json.loads((folder/'config.json').read_text())
    if (c['architectures'],c['hidden_size'],c['num_hidden_layers'],c['head_dim'])!=(['Qwen3ForCausalLM'],2560,36,128):raise ValueError('Unexpected architecture')
    idx=json.loads((folder/'model.safetensors.index.json').read_text())['weight_map'];mapping=gguf.get_tensor_name_map(gguf.MODEL_ARCH.QWEN3,36)
    paths=[folder/f'model-{v:05d}-of-00002.safetensors' for v in (1,2)]
    headers=[header(p,repo,rev) for p in paths];tmp=a.out.with_suffix('.gguf.partial')
    a.out.parent.mkdir(parents=True,exist_ok=True); a.report.parent.mkdir(parents=True,exist_ok=True)
    w=gguf.GGUFWriter(tmp,'qwen3');w.add_name(repo);w.add_quantization_version(gguf.GGML_QUANT_VERSION);w.add_file_type(gguf.LlamaFileType.MOSTLY_Q8_0)
    w.add_context_length(c['max_position_embeddings']);w.add_embedding_length(c['hidden_size']);w.add_block_count(c['num_hidden_layers'])
    w.add_feed_forward_length(c['intermediate_size']);w.add_head_count(c['num_attention_heads']);w.add_head_count_kv(c['num_key_value_heads'])
    w.add_key_length(c['head_dim']);w.add_value_length(c['head_dim']);w.add_rope_dimension_count(c['head_dim']);w.add_rope_freq_base(float(c['rope_theta']))
    w.add_layer_norm_rms_eps(float(c['rms_norm_eps']));vocabulary(w,folder,c)
    names={};selected={};hashes={};q8=gguf.GGMLQuantizationType.Q8_0
    for p,(_,h) in zip(paths,headers):
        for name,v in h.items():
            shape=v['shape'];key=mapping.get_name(name,try_suffixes=('.weight',))
            if not key or v['dtype']!='BF16' or idx[name]!=p.name or len(shape) not in (1,2):raise ValueError(name)
            n=math.prod(shape);size=n*4 if len(shape)==1 else n//32*34
            names[name]=key
            w.add_tensor_info(key,shape,np.dtype(np.float32),size,raw_dtype=(gguf.GGMLQuantizationType.F32 if len(shape)==1 else q8))
    if set(names)!=set(idx) or len(set(names.values()))!=len(idx):raise ValueError('Incomplete tensor map')
    w.write_header_to_file();w.write_kv_data_to_file();w.write_ti_data_to_file()
    native=ctypes.CDLL(str((a.libdir/'libggml-base.so').resolve()))
    quant=native.quantize_row_q8_0_ref;quant.argtypes=[ctypes.c_void_p,ctypes.c_void_p,ctypes.c_int64];quant.restype=None
    for i,(p,(offset,h)) in enumerate(zip(paths,headers),1):
        if a.download_running:
            while not p.is_file():time.sleep(2)
        else:fetch(a.role,i,a.root)
        hashes[p.name]=next(x['lfs']['sha256'] for x in info['siblings'] if x['rfilename']==p.name)
        if digest(p)!=hashes[p.name]:raise ValueError('Source SHA mismatch')
        for n,v in h.items():
            shape=tuple(v['shape']);l,r=v['data_offsets']
            if 2*math.prod(shape)!=r-l:raise ValueError(n)
            raw=np.memmap(p,mode='r',dtype='<u2',offset=offset+l,shape=shape)
            if n in ('lm_head.weight','model.embed_tokens.weight'):hashes[n]=hashlib.sha256(raw).hexdigest()
            if len(shape)==1:
                result=f32(raw);selected[names[n]]=(shape,None,result.copy())
            else:
                nr,nc=shape;pick=sorted({0,nr//2,nr-1});selected[names[n]]=(shape,pick,f32(raw[pick]))
                result=np.empty((nr,nc//32*34),np.uint8);stride=max(1,4*1024**2//nc)
                for j in range(0,nr,stride):
                    mat=f32(raw[j:j+stride])
                    if not np.all(np.isfinite(mat)):raise ValueError('Non-finite input')
                    quant(mat.ctypes.data,result[j:j+stride].ctypes.data,mat.size)
            w.write_tensor_data(result);del result,raw
        if a.discard_source_cache:p.unlink()
        print(a.role,'converted shard',i,flush=True)
    w.close()
    if hashes['lm_head.weight']!=hashes['model.embed_tokens.weight']:raise ValueError('Tied matrix mismatch')
    reader=gguf.GGUFReader(tmp);errs=[]
    for t in reader.tensors:
        shape,ids,src=selected[t.name]
        if tuple(reversed(t.shape))!=shape:raise ValueError('Dimension mismatch')
        if ids is None:
            if not np.array_equal(t.data,src):raise ValueError('Changed full-precision vector')
            continue
        b=t.data[ids];x=gguf.quants.dequantize(b,q8)
        m=np.max(np.abs(src.reshape(-1,32)),axis=1);err=np.max(np.abs((x-src).reshape(-1,32)),axis=1)
        ideal=m/np.float32(127);scale=b.reshape(-1,34)[:,:2].copy().view('<f2').reshape(-1).astype(np.float32)
        if not np.array_equal(scale,ideal.astype(np.float16).astype(np.float32)) or np.any(err>0.5001*ideal+127.01*np.abs(scale-ideal)+1.e-8*m+1.e-12):
            raise ValueError(f'Q8 block rounding bound violated in {t.name}')
        errs.append(float(np.max(err/np.maximum(m,1.e-6))))
    if len(reader.tensors)!=len(names):raise ValueError('Serialized tensor count changed')
    del reader;tmp.replace(a.out)
    report={'role':a.role,'repository':repo,'revision':rev,'architecture':'qwen3','weight_treatment':'Q8_0 matrices, F32 vectors',
            'tensor_count':len(names),'matrix_checks':len(errs),'max_checked_block_relative_error':max(errs),
            'gguf_sha256':digest(a.out),'source_digests':hashes,'tokenizer_sha256':digest(folder/'tokenizer.json'),
            'config_sha256':digest(folder/'config.json'),'converter_sha256':digest(__file__),'native_quantizer_sha256':digest(a.libdir/'libggml-base.so')}
    if a.role=='parent' and report['gguf_sha256']!='f7ddeb7014260ecfe8808f00efea9e0c338735152f1938483bbd049d4d93d06d':
        raise ValueError('Parent does not match the previously verified GGUF')
    a.report.write_text(json.dumps(report,indent=2)+'\n');print(a.role,'model ready',report['gguf_sha256'],flush=True)

if __name__=='__main__':main()
