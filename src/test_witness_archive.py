from dataclasses import replace
from hashlib import sha256
import unittest
from unittest.mock import patch
from scientia_x import DiscoveryProblem
from scientia_x.witness_archive import Archive, transitions
from scientia_x.witness_search import search
from scientia_x.witness_memory import Memory


class Archives(unittest.TestCase):
    def setUp(self):
        self.p = DiscoveryProblem("demo", ("x",), ({"x": 1}, {"x": 2}), (1, 2))
        self.r = search(self.p).receipt
        self.bank = Archive(2)
        self.bank.learn('one', self.p, self.r)

    def test_isolation(self):
        data = self.bank.read('one')
        self.assertEqual(data.writes, 2)
        digest = data.snapshot()
        data.weights[:] = 0
        self.bank.learn('two', self.p, self.r)
        self.assertEqual(self.bank.read('one').snapshot(), digest)
        with self.assertRaises(KeyError):
            self.bank.read('missing')
        self.assertEqual(self.bank.learn('three', self.p, self.r), 'one')
        self.assertEqual(self.bank.domains, ('two', 'three'))

    def test_corruption_and_restart(self):
        raw, pin = self.bank.snapshot()
        self.assertEqual(Archive.restore(raw, expected_digest=pin).snapshot(), (raw, pin))
        with self.assertRaises(ValueError):
            Archive.restore(raw.replace(b'one', b'two'), expected_digest=pin)
        for bad in (raw[:-1], raw+b'!', raw[:8]+bytes([0])+raw[9:], raw[:10]+b'\x00'+raw[11:]):
            with self.assertRaises(ValueError):
                Archive.restore(bad, expected_digest=sha256(bad).hexdigest())

    def test_atomic(self):
        original = self.bank.snapshot()
        with self.assertRaises(ValueError):
            self.bank.learn('bad', self.p, replace(self.r, checks=1))
        with patch.object(Memory, 'observe', side_effect=[None, ArithmeticError()]):
            with self.assertRaises(ArithmeticError):
                self.bank.learn('one', self.p, self.r)
        self.assertEqual(original, self.bank.snapshot())

    def test_all_eliminated(self):
        p = DiscoveryProblem('none', ('x',), ({'x': 0}, {'x': 1}), (5432, 1))
        trace = list(transitions(p, search(p).receipt))
        self.assertEqual(len(trace), 1)
        self.assertEqual(sum(trace[-1][2]), 0)
