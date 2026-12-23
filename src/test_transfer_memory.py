import unittest
from unittest.mock import patch
import numpy as np
from scientia_x import DiscoveryProblem
from scientia_x.transfer_memory import TransferMemory
from scientia_x.witness_search import verify,search


class TransferTests(unittest.TestCase):
    def test_schema_transfer_and_reset(self):
        cache=TransferMemory()
        for i,names in enumerate((('z','a','b'),('v','w','u'),('b','a','z'))):
            rows=tuple(dict(zip(names,(x,x*x-3,1024-i))) for x in range(i-4,i+7))
            p=DiscoveryProblem('holdout',names,rows,tuple(row[names[0]]-row[names[2]] for row in rows))
            r,fit,meta=cache.solve(p)
            self.assertEqual(meta['route'],'transfer' if i else 'compile')
            self.assertEqual(verify(p,r),fit)
            self.assertEqual(fit,verify(p,search(p).receipt))
        self.assertEqual(TransferMemory(1).solve(p)[2]['route'],'cold')
        with patch('scientia_x.transfer_memory.first_failure',return_value=np.zeros(1)):
            with self.assertRaises(ArithmeticError):cache.solve(p)

    def test_extreme_rows(self):
        for d in (1,2,4,5):
            names=tuple('v'+str(i) for i in range(d))
            values=(-1024,1024,0,1,-1)
            rows=tuple(dict.fromkeys(names,x) for x in values)
            for y in (tuple(x**3 for x in values), (2**40,)*5):
                p=DiscoveryProblem('edge',names,rows,y)
                r,fit,_=TransferMemory().solve(p)
                self.assertEqual(fit,verify(p,r))

    def test_capacity_eviction_and_last_failure(self):
        cache=TransferMemory(limit=24000)
        for dimension in (3,2,2,3):
            names=tuple('f'+str(i) for i in range(dimension))
            rows=tuple(dict.fromkeys(names,i) for i in range(256))
            p=DiscoveryProblem('late',names,rows,tuple(range(255))+(1024,))
            r,fit,meta=cache.solve(p)
            self.assertLessEqual(cache.bytes,cache.limit)
            self.assertIn(255,r.witnesses)
            self.assertEqual(verify(p,r),fit)
        self.assertEqual(meta['route'],'compile')
