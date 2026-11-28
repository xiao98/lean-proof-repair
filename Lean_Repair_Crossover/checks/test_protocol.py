"""Small regressions for leakage, seed coupling and the verifier boundary."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from design import ACTIONS,ROOT,read_lines,schedule
from verification import uncomment
from support.checker import clean_suffix

class ProtocolTests(unittest.TestCase):
    def test_paired_prompts(self):
        jobs,episodes,units=schedule();self.assertEqual(len(jobs),348)
        for t in range(1,13):
            prefix=f'holdout/H{t:02}'
            ids=[f'{prefix}/{kind}' for kind in ('reachable','dead_end')]
            self.assertNotEqual(episodes[ids[0]]['routes'],episodes[ids[1]]['routes'])
            arms=[[u for u in units if u['episode']==i] for i in ids]
            for a,b in zip(*arms):
                for action in ACTIONS:
                    same=a['forced'][action]==b['forced'][action]
                    self.assertEqual(same,action!='last')
                    self.assertEqual(jobs[a['forced'][action]]['seed'],jobs[b['forced'][action]]['seed'])

    def test_comment_boundary(self):
        raw='  intro x /- outer /-inner-/ x -/\n  exact x -- explanation\n'
        self.assertEqual(clean_suffix(uncomment(raw))[0],'intro x\nexact x')
        self.assertEqual(uncomment('exact "/- -- /- a" -- c'),'exact "/- -- /- a" ')
        for s in ('exact h /- unfinished','exact h -/','exact "unfinished'):
            with self.assertRaises(ValueError):uncomment(s)
        self.assertIsNotNone(clean_suffix(uncomment('sorry -- no'))[1])
        self.assertIsNotNone(clean_suffix(uncomment('/- fake -/ sorry'))[1])

    def test_private_labels(self):
        jobs,_,_=schedule()
        for row in jobs.values():
            self.assertNotIn('dead_end',row['prompt'])
            self.assertNotIn('noProof',row['prompt'])
            self.assertNotIn('allBranches',row['prompt'])
        self.assertEqual(len(read_lines(ROOT/'data/holdout.jsonl')),24)

if __name__=='__main__':unittest.main()
