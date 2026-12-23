from dataclasses import replace
from unittest.mock import patch
import unittest
import numpy as np
from scientia_x import DiscoveryProblem
from scientia_x.overlap_memory import OverlapMemory
from scientia_x.witness_search import search,verify

class OverlapTests(unittest.TestCase):
    def test_partial(self):
        a=OverlapMemory(threshold=2)
        for k in range(6):
            xs=tuple(dict(x=i,z=i*i) for i in (0,1,2,k+3))
            p=DiscoveryProblem('moving',('x','z'),xs,tuple(r['x']+1 for r in xs))
            r,fit,stats=a.solve(p)
            self.assertEqual(fit,verify(p,r))
            self.assertEqual(fit,verify(p,search(p).receipt))
            self.assertEqual(stats['cached'],0 if k==0 else 3)
        with patch('scientia_x.overlap_memory.first_failure',return_value=np.zeros(1,dtype='H')):
            with self.assertRaises(ArithmeticError): a.solve(p)
        p=replace(p,variable_names=('z','x'))
        self.assertEqual(a.solve(p)[2]['cached'],0)
    def test_capacity(self):
        a=OverlapMemory(limit=1,history=2,threshold=2)
        for k in range(8):
            p=DiscoveryProblem('moving',('x',),({'x':k},), (k,))
            r,fit,_=a.solve(p)
            self.assertEqual(fit,verify(p,r))
        self.assertLessEqual(len(a.seen),2)
        self.assertEqual(a.rows.bytes,0)
