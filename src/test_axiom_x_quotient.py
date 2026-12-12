import copy
import unittest
from unittest.mock import patch
from scientia_x.axiom_quotient import (
    acquire,replay,solve,verify,DIRECTIONS,MONOMIALS,canonical,dot,
)
from scientia_x.axiom_quotient_benchmark import datasets,FAMILIES,session,benchmark

class QuotientTests(unittest.TestCase):
    def test_invent_shared_coordinate_from_sparse_sources(self):
        for seed,a in FAMILIES:
            src,tasks=datasets(seed,a)
            memory=acquire(src,"obstruction")
            self.assertEqual(memory["status"],"SOURCE_CONSISTENT")
            self.assertEqual(replay(memory,src),a)
            for rows in src:
                self.assertEqual(solve(rows,"dense")["status"],"AMBIGUOUS")
            for name,train,test in tasks:
                if name.startswith("ridge-"):
                    result=solve(train,"obstruction",a)
                    self.assertEqual(result["basis"],"ridge")
                    self.assertEqual(verify(result,train,test),"EVALUATION_MATCH")
                    self.assertEqual(len(result["coefficients"]),4)
        self.assertEqual(len(MONOMIALS),20)

    def test_controlled_abstention_and_fallback(self):
        seed,a=FAMILIES[0]
        src,tasks=datasets(seed,a)
        r=session("obstruction",src,tasks)
        results={v["task"]:v for v in r["records"]}
        self.assertEqual(results["insufficient"]["verification"],"ABSTAIN")
        self.assertEqual(results["broken-invariance"]["verification"],"ABSTAIN")
        self.assertEqual(results["regime-change"]["verification"],"EVALUATION_MISMATCH")
        self.assertEqual(results["dense-unrelated"]["verification"],"EVALUATION_MATCH")
        self.assertTrue(results["dense-unrelated"]["fallback"])
        self.assertEqual(results["dense-unrelated"]["basis"],"dense")

    def test_conflicting_structures_and_replay(self):
        src,_=datasets(*FAMILIES[0])
        other,_=datasets(*FAMILIES[1])
        self.assertIsNone(acquire(src+other,"obstruction")["selected"])
        self.assertIsNone(acquire(src[:2],"obstruction")["selected"])
        memory=acquire(src,"obstruction")
        bad=copy.deepcopy(memory)
        bad["events"][0]["evidence"]["collisions"][0]["indices"]=[0,1]
        with self.assertRaises(ValueError):
            replay(bad,src)
        with self.assertRaises(ValueError):
            acquire((src[0],src[0][::-1]),"obstruction")

    def test_conventional_joint_search_is_real_control(self):
        for seed,a in FAMILIES:
            src,_=datasets(seed,a)
            m=acquire(src,"joint_ridge")
            # Conventional search is permitted to find the identical coordinate.
            if m["selected"] is not None:
                self.assertEqual(replay(m,src),a)
            self.assertGreater(m["work"]["candidate_visits"],0)
            for event in m["events"]:
                self.assertIn(list(a),event["evidence"]["feasible"])
        self.assertEqual(canonical((-2,-4,2)),(1,2,-1))

    def test_holdout_isolation_and_budget(self):
        seed,a=FAMILIES[0]
        src,tasks=datasets(seed,a)
        name,train,test=tasks[0]
        first=session("obstruction",src,[(name,train,test)])
        second=session("obstruction",src,[(name,train,tuple((x,y+1) for x,y in test))])
        self.assertEqual(first["memory"],second["memory"])
        self.assertEqual(first["records"][0]["coefficients"],second["records"][0]["coefficients"])
        self.assertEqual(second["records"][0]["verification"],"EVALUATION_MISMATCH")
        with patch("scientia_x.axiom_quotient.CAP",1):
            self.assertEqual(acquire(src,"obstruction")["status"],"UNRESOLVED_BUDGET")
            r=solve(train,"obstruction",a)
            self.assertEqual(r["status"],"UNRESOLVED_BUDGET")
            self.assertIsNone(r["coefficients"])

    def test_benchmark_preserves_all_arms(self):
        r=benchmark(rounds=1)
        self.assertFalse(r["blind"])
        self.assertEqual(len(r["sessions"]),15)
        self.assertEqual(r["summary"]["obstruction"]["ridge_matches"],24)
        self.assertEqual(r["summary"]["obstruction"]["mismatches"],3)
        self.assertEqual(r["summary"]["obstruction"]["training_mismatches"],0)
        self.assertEqual(set(r["comparisons"]),{"dense","direct_ridge","successful","joint_ridge"})
