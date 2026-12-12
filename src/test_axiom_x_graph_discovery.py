import copy
import unittest
from itertools import product
from unittest.mock import patch

from scientia_x.axiom_graph_discovery import (
    ARMS, ALL_QUERIES, HOLDOUT, QUERIES, Archive, audit, cost, discover,
    graph, independent_models, independent_predict, models, simulate,
)
from scientia_x.axiom_graph_benchmark import CASES, benchmark, oracle, session


class GraphDiscoveryTests(unittest.TestCase):
    def test_complete_grammar_and_independent_execution(self):
        universe=models()
        self.assertEqual(universe,independent_models())
        self.assertEqual(len(universe),len(set(universe)))
        # Every complete intervention response signature identifies exactly one
        # model in the finite class (double clamps expose its truth tables).
        signatures=set()
        for m in universe:
            signature=tuple(simulate(m,q) for q in ((),)+ALL_QUERIES)
            self.assertEqual(signature,tuple(independent_predict(m,q) for q in ((),)+ALL_QUERIES))
            signatures.add(signature)
        self.assertEqual(len(signatures),len(universe))

    def test_all_policies_preserve_true_candidate_and_budget(self):
        for arm in ARMS:
            for name,m in CASES:
                if m is None:
                    continue
                r=session(arm,name,m)
                self.assertIn(list(m),r["survivors"],(arm,name))
                self.assertLessEqual(r["spent"],r["budget"])
                self.assertIsNot(r["correct_model"],False)
                used=[tuple(tuple(p) for p in t["event"]["query"]) for t in r["trace"]]
                self.assertEqual(len(used),len(set(used)))
                self.assertTrue(set(used)<=set(QUERIES))
                if r["status"]=="UNIQUE_BOUNDED":
                    self.assertEqual(r["model"],list(m))
                else:
                    self.assertIsNone(r["model"])
                if name=="holdout-shift":
                    self.assertNotEqual(r["verification"],"EVALUATION_MATCH")

    def test_exact_policy_small_archives(self):
        a=Archive((0,0,0))
        # Check optimality against direct, independent brute force on every
        # pair in a small subset; pairs not split by the catalog cost zero.
        for i,j in [(0,1),(0,2),(1,3),(2,5),(3,7)]:
            mask=(1<<i)|(1<<j)
            possible=[cost(q) for q in QUERIES
                      if independent_predict(a.models[i],q)!=independent_predict(a.models[j],q)]
            actual,q=a.optimal(mask)
            self.assertEqual(actual,min(possible,default=0))
            if q is not None:
                self.assertEqual(cost(q),actual)
        # Compare the dynamic program with explicit finite decision trees
        # for a four-model archive. No cache or production split routine.
        subset=tuple(a.models[i] for i in range(4))
        def brute(ms):
            options=[]
            for q in QUERIES:
                groups={}
                for m in ms:
                    groups.setdefault(independent_predict(m,q),[]).append(m)
                if len(groups)>1:
                    options.append(cost(q)+max(brute(tuple(g)) for g in groups.values()))
            return min(options,default=0)
        self.assertEqual(a.optimal(15)[0],brute(subset))

    def test_outside_class_and_feedback(self):
        for arm in ARMS:
            r=session(arm,"feedback-outside",None,budget=30)
            self.assertNotEqual(r["verification"],"EVALUATION_MATCH")
            self.assertIsNone(r["model"])
        r=discover((0,0,0),lambda q: (_ for _ in ()).throw(AssertionError("no query permitted")),
                   "obstruction",budget=0)
        self.assertEqual(r["status"],"UNRESOLVED_BUDGET")
        self.assertIsNone(r["model"])
        r=discover((0,0,0),lambda q: (_ for _ in ()).throw(AssertionError("no query permitted")),
                   "exact_policy",plan_cap=1)
        self.assertEqual(r["status"],"UNRESOLVED_PLANNER")
        self.assertIsNone(r["model"])

    def test_independent_replay_and_tampering(self):
        m=(0,12,10)
        r=session("entropy","chain",m)
        evaluation=tuple((q,independent_predict(m,q)) for q in HOLDOUT)
        self.assertEqual(audit(r,simulate(m),evaluation),r["verification"])
        bad=copy.deepcopy(r)
        bad["trace"][0]["event"]["after"]+=1
        with self.assertRaises(ValueError):
            audit(bad,simulate(m),evaluation)
        bad=copy.deepcopy(r)
        bad["survivors"]=[]
        with self.assertRaises(ValueError):
            audit(bad,simulate(m),evaluation)
        with self.assertRaises(ValueError):
            audit(r,simulate(m),evaluation[:1])
        with self.assertRaises(ValueError):
            discover((0,0,0),lambda q:(2,2,2),"fixed")

    def test_benchmark_controls_preserved(self):
        r=benchmark(rounds=1)
        self.assertFalse(r["blind"])
        self.assertEqual(len(r["records"]),len(ARMS)*len(CASES))
        for arm in ARMS:
            s=r["summary"][arm]
            self.assertEqual(s["matches"]+s["mismatches"]+s["abstentions"],len(CASES))
            self.assertEqual(s["wrong_unique_in_class"],0)


if __name__=="__main__":
    unittest.main()
