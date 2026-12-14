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

    def test_stronger_parity_and_batched_joint_controls(self):
        from scientia_x.axiom_demand_synthesis import parity_bound
        exact = parity_bound(4, 7)
        self.assertEqual(exact['status'], 'FEASIBLE')
        self.assertTrue(exact['optimal'])
        self.assertEqual(exact['subset_inspections'], 85)
        self.assertEqual(replay(4, exact['schedule']),
                         dict(distance=3, correct=128, trajectories=128))
        self.assertEqual(parity_bound(4, 6)['status'], 'IMPOSSIBLE_PACKING_BOUND')
        self.assertEqual(parity_bound(4, 7, max_work=84)['status'], 'UNRESOLVED_BUDGET')
        self.assertEqual(parity_bound(3, 16)['status'], 'NO_CODE_IN_PARITY_SUBGRAMMAR')
        # The existing Experiment 014 witness is a stronger 3-bit baseline.
        self.assertEqual(replay(3, (30, 102, 120, 172, 178, 202)),
                         dict(distance=3, correct=56, trajectories=56))
        batched = synthesize(4, 16, arm='joint_batch')
        self.assertEqual(batched['status'], 'FEASIBLE')
        self.assertEqual(batched['schedule'], synthesize(4, 16, arm='full')['schedule'])
        self.assertEqual(replay(4, batched['schedule'])['correct'], 208)
        limited = synthesize(4, 16, arm='joint_batch', max_scores=1)
        self.assertEqual(limited['status'], 'UNRESOLVED_SCORE_BUDGET')
        self.assertLessEqual(limited['score_evaluations'], 1)
