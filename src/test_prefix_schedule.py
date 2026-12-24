from dataclasses import replace
from itertools import permutations
import random
from unittest import TestCase
from scientia_x.prefix_schedule import schedule, check_minimum


class PrefixTests(TestCase):
    def test_exact_on_duplicates_and_prefixes(self):
        for batch in permutations((b"cab", b"cat", b"ca", b"cab", b"x")):
            plan = schedule(batch)
            self.assertEqual(check_minimum(batch, plan), 5)
            self.assertEqual(plan.original, 12)

    def test_random(self):
        rng = random.Random(814)
        for _ in range(100):
            batch = [bytes(rng.randrange(4) for _ in range(rng.randint(1, 15))) for i in range(20)]
            bound = len({v[:i+1] for v in batch for i in range(len(v))})
            self.assertEqual(check_minimum(batch, schedule(batch)), bound)

    def test_reject(self):
        b = [b"a", b"b"]
        for p in (replace(schedule(b), steps=((0, 0), (1, 1))),
                  replace(schedule(b), positions=3), replace(schedule(b), steps=((0, 0), (0, 1)))):
            with self.assertRaises(ValueError):
                check_minimum(b, p)
        for bad in ([], [b""], [1], [b"abc"]*4097):
            with self.assertRaises(ValueError):
                schedule(bad)
