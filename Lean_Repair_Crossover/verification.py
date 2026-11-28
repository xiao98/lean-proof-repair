"""Allow training-format Lean comments while verifying only the supplied suffix."""
from support.checker import verify

def uncomment(raw):
    out=[];i=0;depth=0;string=False
    while i<len(raw):
        c=raw[i];pair=raw[i:i+2]
        if depth:
            if pair=='/-':depth+=1;i+=2
            elif pair=='-/':depth-=1;i+=2
            else:
                if c=='\n':out.append(c)
                i+=1
        elif string:
            out.append(c);i+=1
            if c=='\\' and i<len(raw):out.append(raw[i]);i+=1
            elif c=='"':string=False
        elif pair=='/-':out.append(' ');depth=1;i+=2
        elif pair=='-/':raise ValueError('unmatched_comment')
        elif pair=='--':
            j=raw.find('\n',i);i=len(raw) if j<0 else j
        else:
            out.append(c);i+=1
            if c=='"':string=True
    if depth or string:raise ValueError('unclosed_comment_or_string')
    return ''.join(out)

def check(decl,prefix,raw):
    try:clean=uncomment(raw)
    except ValueError as exc:
        return dict(accepted=False,status=str(exc),messages=[],suffix=None,axioms=None)
    return verify(decl,prefix,clean)
