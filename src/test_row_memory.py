from dataclasses import replace
from unittest.mock import patch
import unittest
import numpy as np
from scientia_x import DiscoveryProblem
from scientia_x.row_memory import RowMemory
from scientia_x.witness_search import search, verify
from scientia_x.validated_archive import ValidatedArchive


class PanelTests(unittest.TestCase):
    def setUp(self):
        self.p = DiscoveryProblem('one', ('x', 'z'), tuple(dict(x=i, z=i*i) for i in range(-3,4)),
                                  tuple(range(-3,4)))

    def test_targets_and_order(self):
        bank = RowMemory()
        self.assertTrue(bank.prime(self.p))
        for ys in (self.p.train_y, [0]*7, [999999]*7, [i*i for i in range(-3,4)]):
            p = replace(self.p, train_y=ys, train_x=tuple(reversed(self.p.train_x)))
            mode, receipt, live = bank.solve(p)
            self.assertEqual(mode, 'panel')
            self.assertEqual(live, verify(p, receipt))
            self.assertEqual(live, verify(p, search(p).receipt))
        other = replace(self.p, variable_names=('z', 'x'))
        self.assertEqual(bank.solve(other)[0], 'cold')
        self.assertEqual(bank.solve(other, archive=ValidatedArchive('panel'))[0], 'pooled')

    def test_capacity(self):
        b = RowMemory(1)
        self.assertFalse(b.prime(self.p))
        self.assertEqual(b.bytes, 0)
        b = RowMemory()
        b.prime(self.p)
        c = RowMemory(b.bytes)
        self.assertTrue(c.prime(self.p))
        self.assertTrue(c.prime(replace(self.p, variable_names=('z','x'))))
        self.assertEqual(c.solve(self.p)[0], 'cold')
        self.assertLessEqual(c.bytes, c.limit)

    def test_backend_fault(self):
        b = RowMemory()
        b.prime(self.p)
        with patch('scientia_x.row_memory.first_failure', return_value=np.zeros(4, dtype='H')):
            with self.assertRaises(ArithmeticError):
                b.solve(self.p)

    def test_recurrence(self):
        from scientia_x.row_memory import RecurrentPanels
        b=RecurrentPanels(history=2,threshold=3)
        for expected in ('cold','cold','panel','panel'):
            mode,r,live=b.solve(self.p)
            self.assertEqual(expected,mode)
            self.assertEqual(live,verify(self.p,r))
        for i in range(5):
            p=replace(self.p,train_x=tuple(dict(x=q['x']+10*i,z=q['z']) for q in self.p.train_x))
            mode,r,live=b.solve(p)
            self.assertEqual(live,verify(p,r))
        self.assertLessEqual(len(b._seen),2)
        self.assertLessEqual(b.rows.bytes,b.rows.limit)
