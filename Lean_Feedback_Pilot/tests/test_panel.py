"""A regression check for accidental interchange of selector/executor axes."""
import json
import tempfile
import unittest
from pathlib import Path
from analyze import score
from run import digest


class PairedPanel(unittest.TestCase):
    def test_selects_exactly_one_continuation_per_cell(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory); ep=path/'episodes.jsonl'
            ep.write_text(json.dumps({'theorem':'T01','kind':'observed','family':'test','rejected':'bad'})+'\n')
            info={'episodes_sha256':digest(ep),'seeds':[1],'theorems':['T01'],'expected_backend_calls':8}
            (path/'manifest.json').write_text(json.dumps(info))
            records=[]
            for d in (0,1):
                for name in ('select','root','branch','last'):
                    r={'theorem':'T01','kind':'observed','replicate':1,'component':name,'detailed':d,
                       'input_tokens':15,'output_tokens':1,'prompt_sha256':name+str(d),'seed':1,'raw':'A'}
                    if name=='select':r['action']='root' if d==0 else 'branch'
                    else:
                        # The unused last action always succeeds. It must not lift any deployed score.
                        yes=name=='last' or (name=='root' and d==1) or (name=='branch' and d==0)
                        r.update(accepted=yes,status='accepted' if yes else 'lean_error',suffix='example-tactic')
                    records.append(r)
            (path/'calls.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in records))
            panel,summary,_=score(path,ep)
            self.assertEqual([panel[0][f] for f in ('S00','S01','S10','S11')],[0,1,1,0])
            self.assertEqual(summary['effects']['interaction']['mean'],-2)
            self.assertEqual(summary['metrics']['S00']['n'],1)
            records[0]['input_tokens']+=1
            (path/'calls.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in records))
            with self.assertRaisesRegex(ValueError,'unequal-length'):score(path,ep)


if __name__=='__main__':unittest.main()
