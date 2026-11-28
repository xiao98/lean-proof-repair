import itertools
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from replay_cost import bounds
class SharpBounds(unittest.TestCase):
    def test_mixed_sign_and_cancellation(self):
        w={'same':0,'more':3,'less':-2,'fixed':-1}
        outcomes=[sum(v*dict(zip(w,x))[k] for k,v in w.items()) for x in itertools.product((0,1),repeat=len(w)) if x[-1]==1]
        self.assertEqual(bounds(w,{'fixed':1}),(min(outcomes),max(outcomes)))
        for label in (0,1):
            lo,hi=bounds(w,{'fixed':1,'more':label})
            self.assertEqual(hi-lo,2)
    def test_all_known(self):
        self.assertEqual(bounds({'first':3,'second':-2},{'first':0,'second':1}),(-2,-2))
