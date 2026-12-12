import copy
import unittest
from scientia_x.axiom_quotient_controls import acquire_control,replay_control,ARMS
from scientia_x.axiom_quotient_controls_benchmark import source_regime,session,benchmark
from scientia_x.axiom_quotient_benchmark import FAMILIES

class QuotientControlTests(unittest.TestCase):
    def test_strong_controls_clean_and_contaminated(self):
        for seed,a in FAMILIES:
            for regime in ("clean","accidental_collision"):
                src,tasks=source_regime(seed,a,regime)
                for arm in ARMS:
                    m=acquire_control(src,arm)
                    self.assertEqual(replay_control(m,src),a,(seed,regime,arm))
                    result=session(arm,src,tasks)
                    self.assertEqual(sum(r["verification"]=="EVALUATION_MATCH" and
                                         r["task"].startswith("ridge-") for r in result["records"]),8)
                    self.assertEqual(sum(r["verification"]=="EVALUATION_MISMATCH"
                                         for r in result["records"]),1)
    def test_nonrepeated_witness_limitation(self):
        for seed,a in FAMILIES:
            src,tasks=source_regime(seed,a,"nonrepeated_witnesses")
            self.assertIsNone(acquire_control(src,"obstruction")["selected"])
            self.assertEqual(replay_control(acquire_control(src,"collision_consensus"),src),a)
            m=acquire_control(src,"joint_pruned")
            if m["selected"] is not None:
                self.assertEqual(tuple(m["selected"]),a)
    def test_replay_and_duplicate_protection(self):
        src,_=source_regime(*FAMILIES[0],"clean")
        for arm in ARMS:
            m=acquire_control(src,arm)
            bad=copy.deepcopy(m)
            bad["selected"]=[1,0,0]
            with self.assertRaises(ValueError):
                replay_control(bad,src)
            with self.assertRaises(ValueError):
                acquire_control((src[0],src[0][::-1]),arm)
    def test_benchmark_controls_preserved(self):
        r=benchmark(rounds=1)
        self.assertFalse(r["blind"])
        self.assertEqual(len(r["sessions"]),27)
        for regime in ("clean","accidental_collision"):
            self.assertEqual(r["summary"][regime]["obstruction"]["ridge_matches"],24)
            self.assertTrue(r["comparisons"][regime]["collision_consensus"]["matched_outcomes"])
        self.assertEqual(r["summary"]["nonrepeated_witnesses"]["obstruction"]["ridge_matches"],0)
        self.assertEqual(r["summary"]["nonrepeated_witnesses"]["collision_consensus"]["ridge_matches"],24)
        self.assertFalse(r["comparisons"]["nonrepeated_witnesses"]["collision_consensus"]["matched_outcomes"])
