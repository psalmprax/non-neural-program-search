import unittest
from scientia_x.axiom_demand_synthesis import replay, synthesize


class DemandSynthesisTests(unittest.TestCase):
    def test_finite_arms_and_fault_replay(self):
        for n in (3, 4):
            with self.subTest(n=n):
                arms = {arm: synthesize(n, 16, arm=arm) for arm in ('full', 'rows', 'joint')}
                # Joint streaming implements the same greedy decisions as eager rows.
                self.assertEqual(arms['rows']['schedule'], arms['joint']['schedule'])
                for arm, result in arms.items():
                    self.assertEqual(result, synthesize(n, 16, arm=arm))
                    check = replay(n, result['schedule'])
                    self.assertEqual(check['correct'] == check['trajectories'], result['status'] == 'FEASIBLE')
                    self.assertEqual(check['distance'] >= 3, result['status'] == 'FEASIBLE')
                    self.assertFalse(result['optimal'])
                self.assertEqual(arms['full']['status'], 'FEASIBLE')
                # Preserve the negative result rather than claiming joint superiority.
                self.assertGreater(arms['joint']['work'], arms['rows']['work'])
                if n == 4:
                    self.assertEqual(arms['joint']['status'], 'UNRESOLVED_GREEDY')

    def test_budget_and_permission_controls(self):
        for n, lower in ((3, 6), (4, 7)):
            self.assertEqual(synthesize(n, lower-1)['status'], 'IMPOSSIBLE_PACKING_BOUND')
            result = synthesize(n, 16, max_work=1)
            self.assertEqual((result['status'], result['work']), ('UNRESOLVED_BUDGET', 1))
        for bad in ((0,), (30, 30), (170,)):
            with self.assertRaises(ValueError):
                replay(3, bad)
        with self.assertRaises(ValueError):
            synthesize(5, 16)
