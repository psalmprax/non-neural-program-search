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

    def test_weighted_correlated_domain_optimum(self):
        from scientia_x.axiom_demand_synthesis import weighted_parity, replay_domain_faults
        masks = [m for m in range(1, 16) if m.bit_count() >= 2]
        costs = {m: m.bit_count() for m in masks}
        separate = {m: m for m in masks}
        independent = weighted_parity(4, 11, costs, separate)
        self.assertEqual((independent['status'], independent['cost'], independent['work']),
                         ('OPTIMAL_PARITY_SUBGRAMMAR', 19, 562))
        domains = {m: i % 4 for i, m in enumerate(masks)}
        correlated = weighted_parity(4, 11, costs, domains)
        self.assertEqual((correlated['status'], correlated['cost'], len(correlated['masks'])),
                         ('OPTIMAL_PARITY_SUBGRAMMAR', 23, 9))
        checked = replay_domain_faults(4, correlated['schedule'],
                                       [domains[m] for m in correlated['masks']])
        self.assertEqual(checked, dict(correct=272, trajectories=272,
                                       error_patterns=17, ambiguous_words=0))
        # The independent-fault optimum must not be accepted under grouped faults.
        bad = replay_domain_faults(4, independent['schedule'],
                                   [domains[m] for m in independent['masks']])
        self.assertGreater(bad['ambiguous_words'], 0)
        self.assertEqual(weighted_parity(4, 11, costs, domains, max_work=1)['status'],
                         'UNRESOLVED_BUDGET')
        self.assertEqual(weighted_parity(4, 11, costs, dict.fromkeys(masks, 0))['status'],
                         'NO_CODE_IN_PARITY_SUBGRAMMAR')
        with self.assertRaises(ValueError):
            weighted_parity(4, 11, {**costs, 3: 0}, domains)

    def test_full_boolean_milp_comparator_and_anf_cost(self):
        from scientia_x.axiom_demand_synthesis import anf_cost, milp_compare
        self.assertEqual(anf_cost(3, 102), 2)  # x xor y
        self.assertEqual(anf_cost(3, 170), 1)  # forbidden singleton
        for n, slots, trajectories in ((3, 6, 56), (4, 7, 128)):
            result = milp_compare(n, slots, cost_model='unit', seconds=1)
            self.assertEqual(result['status'], 'CERTIFIED_OPTIMAL')
            self.assertEqual(result['cost'], slots)
            self.assertIsInstance(result['solver'], int)
            self.assertEqual(replay(n, result['schedule'])['correct'], trajectories)
        result = milp_compare(3, 6, seconds=1)
        self.assertIn(result['status'], ('CERTIFIED_OPTIMAL', 'FEASIBLE_UNCERTIFIED'))
        self.assertEqual(replay(3, result['schedule'])['correct'], 56)
        self.assertEqual(result['cost'], sum(anf_cost(3, t) for t in result['schedule']))
        self.assertGreaterEqual(result['cost'], result['lower_bound'])
        self.assertEqual(milp_compare(4, 6)['status'], 'IMPOSSIBLE_PACKING_BOUND')

    def test_matched_schedule_search_three_arms(self):
        from scientia_x.axiom_demand_synthesis import matched_schedule_search
        for n, slots in ((3, 6), (4, 7)):
            result = matched_schedule_search(n, slots, evaluations=32)
            self.assertEqual(result, matched_schedule_search(n, slots, evaluations=32))
            checks = set()
            for arm in result['arms'].values():
                self.assertEqual(arm['evaluations'], 32)
                checks.add(arm['pair_slot_checks'])
                receipt = replay(n, arm['schedule'])
                self.assertEqual(arm['distance'], receipt['distance'])
                self.assertEqual(arm['feasible'], receipt['correct'] == receipt['trajectories'])
            self.assertEqual(len(checks), 1)

    def test_exact_weighted_full_boolean_bounds(self):
        from scientia_x.axiom_demand_synthesis import (
            certified_cost_compare, certify_below_cost, verify_cost_bound, anf_cost)
        for n, optimum in ((3, 23), (4, 19)):
            with self.subTest(n=n):
                proof = certify_below_cost(n, 11, optimum-1, max_work=500000)
                self.assertEqual(proof['status'], 'NO_CODE_AT_OR_BELOW_COST')
                self.assertEqual(certify_below_cost(n, 11, optimum-1, max_work=1)['status'],
                                 'UNRESOLVED_BUDGET')
                witness = certify_below_cost(n, 11, optimum, max_work=500000)
                self.assertEqual(witness['status'], 'FEASIBLE')
                self.assertEqual(sum(anf_cost(n, t) for t in witness['schedule']), optimum)
                check = replay(n, witness['schedule'])
                self.assertEqual(check['correct'], check['trajectories'])
                result = certified_cost_compare(n, 11, seconds=2, proof_work=500000)
                self.assertEqual((result['status'], result['cost'], result['lower_bound']),
                                 ('CERTIFIED_OPTIMAL', optimum, optimum))
                self.assertEqual(verify_cost_bound(n, result['dual_weights']), result['dual_lower_bound'])
                # Even deliberately infeasible dual weights are safe: the
                # independently computed box penalties correct their bound.
                self.assertLessEqual(verify_cost_bound(n, [10**12]*len(result['dual_weights'])), optimum)
                with self.assertRaises(ValueError):
                    verify_cost_bound(n, [-1]*len(result['dual_weights']))

    def test_exact_correlated_full_boolean_domain_join(self):
        from scientia_x.axiom_demand_synthesis import (
            _boolean_catalog, certified_cost_compare, certify_below_cost,
            verify_cost_bound, replay_domain_faults, _certify_grouped)
        masks = [m for m in range(1, 16) if m.bit_count() >= 2]
        tables = [sum(((x & m).bit_count() % 2) << x for x in range(16)) for m in masks]
        parity_domains = {t: i % 4 for i, t in enumerate(tables)}
        catalog = _boolean_catalog(4)
        domains = [parity_domains.get(t, i % 4) for i, t in enumerate(catalog)]
        proof = certify_below_cost(4, 11, 22, domain_ids=domains, max_work=500000)
        self.assertEqual(proof['status'], 'NO_CODE_AT_OR_BELOW_COST')
        self.assertEqual(certify_below_cost(4, 11, 22, domain_ids=domains, max_work=1)['status'],
                         'UNRESOLVED_BUDGET')
        result = certified_cost_compare(4, 11, domain_ids=domains, seconds=1, proof_work=500000)
        self.assertEqual((result['status'], result['cost'], result['lower_bound']),
                         ('CERTIFIED_OPTIMAL', 23, 23))
        domain_map = dict(zip(catalog, domains))
        check = replay_domain_faults(4, result['schedule'], [domain_map[t] for t in result['schedule']])
        self.assertEqual(check['correct'], check['trajectories'])
        self.assertEqual(verify_cost_bound(4, result['dual_weights'], domain_ids=domains),
                         result['dual_lower_bound'])
        # Cross-check the join against the separately implemented exhaustive
        # parity comparator on a smaller grammar with known optimum 23.
        for cutoff, expected in ((22, 'NO_CODE_AT_OR_BELOW_COST'), (23, 'FEASIBLE')):
            control = _certify_grouped(4, 11, cutoff, tables, [m.bit_count() for m in masks],
                                       list(parity_domains.values()), 8, 500000)
            self.assertEqual(control['status'], expected)
        self.assertEqual(certify_below_cost(4, 7, 100, domain_ids=domains)['status'],
                         'NO_CODE_AT_OR_BELOW_COST')
        with self.assertRaises(ValueError):
            certify_below_cost(4, 11, 22, domain_ids=[0]*len(catalog))

    def test_certified_comparator_freezes_domain_assignment(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from scientia_x.axiom_demand_synthesis import (
            _boolean_catalog, certified_cost_compare, replay_domain_faults)
        masks = [m for m in range(1, 16) if m.bit_count() >= 2]
        tables = [sum(((x & m).bit_count() % 2) << x for x in range(16)) for m in masks]
        parity_domains = {t: i % 4 for i, t in enumerate(tables)}
        catalog = _boolean_catalog(4)
        domains = [parity_domains.get(t, i % 4) for i, t in enumerate(catalog)]
        original = dict(zip(catalog, domains))
        def mutate(*args, **kwargs):
            domains[:] = [0]*len(domains)
            return SimpleNamespace(status=1, ineqlin=None)
        # Simulate caller mutation while the optional numerical solver runs.
        # The exact search must use the original validated fault model.
        with (patch('scipy.optimize.linprog', side_effect=mutate),
              patch('scipy.optimize.milp', return_value=SimpleNamespace(status=1, x=None))):
            result = certified_cost_compare(4, 11, domain_ids=domains, seconds=1, proof_work=500000)
        self.assertEqual((result['status'], result['cost'], result['lower_bound']),
                         ('CERTIFIED_OPTIMAL', 23, 23))
        checked = replay_domain_faults(4, result['schedule'], [original[t] for t in result['schedule']])
        self.assertEqual(checked['correct'], checked['trajectories'])
        self.assertEqual(set(domains), {0})
