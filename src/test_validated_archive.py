from dataclasses import replace
from hashlib import sha256
import unittest
from scientia_x import DiscoveryProblem
from scientia_x.validated_archive import ValidatedArchive, signature
from scientia_x.witness_search import search, verify
from scientia_x.compact_archive import LIMIT


def task(k):
    xs = tuple(dict(x=a, y=b) for a in range(-1, 2) for b in range(-1, 2))
    return DiscoveryProblem('trial', ('x', 'y'), xs, tuple(
        (x['x'], x['y'], -x['x'], -x['y'], x['x']*x['y'])[k] for x in xs), target_name='z')


class Routed(unittest.TestCase):
    def test_isolation(self):
        b = ValidatedArchive('alpha')
        p, q, r = map(task, range(3))
        self.assertEqual(len(set(map(signature, (p, q, r)))), 3)
        for t in (p, q):
            b.learn(t, search(t).receipt)
        b.protect(p)
        raw, seal = b.snapshot()
        self.assertLess(len(raw), LIMIT)
        with self.assertRaises(ValueError):
            b.load(raw, seal, project='beta')
        b = b.load(raw, seal, project='alpha')
        self.assertEqual(b.learn(r, search(r).receipt), signature(q))
        self.assertEqual(b.select(q)[0], 'pooled')
        b.protect(r)
        old = b.snapshot()
        with self.assertRaises(ValueError):
            b.learn(q, search(q).receipt)
        self.assertEqual(b.snapshot(), old)

    def test_atomic(self):
        b = ValidatedArchive('project', 5)
        for k in range(5):
            p = task(k)
            receipt = search(p).receipt
            for _ in range(4):
                b.learn(p, receipt)
            old = b.snapshot()
            b.read(p).weights.fill(99)
            with self.assertRaises(ValueError):
                b.learn(p, replace(receipt, checks=-1))
            self.assertEqual(b.snapshot(), old)
            self.assertEqual(b.solve(p)[2], verify(p, receipt))
        raw, pin = b.snapshot()
        self.assertEqual(b.load(raw, pin, project='project').snapshot(), (raw, pin))
        with self.assertRaises(ValueError):
            b.load(raw[:-3], sha256(raw[:-3]).hexdigest(), project='project')
        with self.assertRaises(ValueError):
            b.load(raw, 'wrong', project='project')

    def test_gate(self):
        b = ValidatedArchive('test')
        p = task(0)
        b.learn(p, search(p).receipt)
        k = signature(p)
        blob = b._slots[k][-1]
        for count, a, expected in ((2, 0., 'pooled'), (3, .2, 'specialist'), (4, 1., 'pooled')):
            b._slots[k] = (False, count, a, .7, blob)
            self.assertEqual(b.select(p)[0], expected)
