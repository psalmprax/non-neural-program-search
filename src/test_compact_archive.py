from dataclasses import replace
from hashlib import sha256
import unittest
import numpy as np
from scientia_x import DiscoveryProblem
from scientia_x.compact_archive import Compact, encode, decode, route, LIMIT
from scientia_x.witness_memory import Memory
from scientia_x.witness_search import search, verify


def problem(d=1, binary=True):
    names = tuple('abcd'[:d])
    xs = (0, 1) if binary else (0, -4)
    return DiscoveryProblem('bounded', names, tuple(dict.fromkeys(names, x) for x in xs), xs)


class CompactTests(unittest.TestCase):
    def test_only_public_rows(self):
        p = problem(2)
        self.assertEqual(route(p), route(replace(p, train_y=(2, 3))))
        self.assertEqual(route(p), route(replace(p, train_x=tuple(reversed(p.train_x)))))
        self.assertNotEqual(route(p), route(problem(2, False)))
        self.assertNotEqual(route(p), route(problem(1)))

    def test_bounded_and_eviction(self):
        bank = Compact()
        a, b, c, d = (problem(1), problem(1, False), problem(2), problem(2, False))
        for p in (a, b, c, a):
            self.assertIsNone(bank.learn(p, search(p).receipt))
        raw, seal = bank.snapshot()
        self.assertEqual(len(raw), 61667)
        self.assertLess(len(raw), LIMIT)
        revived = Compact.load(raw, seal)
        self.assertEqual(revived.snapshot(), (raw, seal))
        self.assertEqual(revived.read(a).writes, 4)
        self.assertEqual(revived.learn(d, search(d).receipt), route(b))
        with self.assertRaises(KeyError):
            revived.read(b)
        for p in (a, c, d):
            self.assertEqual(verify(p, search(p, memory=revived.read(p), policy='predict').receipt),
                             verify(p, search(p).receipt))

    def test_tampering_and_isolation(self):
        p = problem()
        r = search(p).receipt
        b = Compact()
        b.learn(p, r)
        raw, seal = b.snapshot()
        b.read(p).weights[:] = 0
        with self.assertRaises(ValueError):
            b.learn(p, replace(r, checks=1))
        self.assertEqual((raw, seal), b.snapshot())
        with self.assertRaises(ValueError):
            Compact.load(raw[:-1]+b'!', seal)
        for bad in (raw[:-1], raw[:8]+b'\x11'+raw[9:], raw[:7]+b'\x02'+raw[8:]+raw[8:],
                    raw[:17]+b'\x00'*4+raw[21:]):
            with self.assertRaises(ValueError):
                Compact.load(bad, sha256(bad).hexdigest())

    def test_factor(self):
        model = Memory.empty()
        rng = np.random.default_rng(2)
        for _ in range(64):
            v = rng.normal(size=96)
            model.observe(v/np.linalg.norm(v), np.array([4, 3, 5, 1]), np.array([1, 1, 1, 0]))
        result = decode(encode(model))
        np.testing.assert_allclose(result.precision_inv, model.precision_inv, atol=2e-6)
        np.testing.assert_allclose(result.weights, model.weights, atol=1e-6)
