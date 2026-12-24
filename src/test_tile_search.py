from unittest import TestCase
from scientia_x.tile_search import balanced, programs


def enumerate_plans(n, limit):
    if not n:
        yield ()
    for i in range(1, min(n, limit)+1):
        for rest in enumerate_plans(n-i, i):
            yield (i,)+rest


class SearchTests(TestCase):
    def test_exhaustive(self):
        for costs in [(1, 2, 3), (10, 4, 9, 8, 6), (9,)]:
            for n in range(1, 20):
                expected = sorted(((sum(costs[i-1] for i in p), p)
                                   for p in enumerate_plans(n, len(costs))),
                                  key=lambda x: (x[0], len(x[1]), x[1]))
                self.assertEqual(programs(n, costs, 11), expected[:11])

    def test_tail_and_bounds(self):
        self.assertEqual(balanced(43, 6), (6,)*6+(4, 3))
        for b in range(1, 17):
            for n in range(1, 257):
                p = balanced(n, b)
                self.assertEqual((sum(p), len(p), max(p) <= b), (n, -(-n//b), True))
        for args in [(0, [1]), (257, [1]), (4, [True]), (4, [0]), (1, [])]:
            with self.assertRaises(ValueError):
                programs(*args)
