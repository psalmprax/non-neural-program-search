import copy
import unittest
from fractions import Fraction
from itertools import combinations
from scientia_x.axiom_coevolution import (
    ARMS, INITIAL, HOLDOUT, MAX_X, CAP, Work, universe, independent_universe,
    predict, candidates, witness, run, audit, digest,
)
from scientia_x.axiom_coevolution_benchmark import CASES, oracle, session, benchmark

class CoevolutionTests(unittest.TestCase):
    def test_complete_grammar_and_exact_lifting(self):
        self.assertEqual(universe(),independent_universe())
        self.assertEqual(len(universe()),len(set(universe())))
        for name,m in CASES:
            f=oracle(name,m)
            for points in ((0,1),(0,1,2),(0,1,2,3)):
                rows=tuple((x,f(x)) for x in points)
                expected=candidates(rows,"enumeration_grid",Work(CAP))
                for arm in ("elimination_grid","relation_witness"):
                    self.assertEqual(candidates(rows,arm,Work(CAP)),expected)

    def test_algebraic_witness_bound_and_domain(self):
        # Exhaustive finite universe pairs: a cubic cross difference cannot
        # vanish at four distinct points. Test with initial inputs unavailable.
        for a,b in combinations(universe(),2):
            x,p=witness(a,b,{0,1},Work(CAP))
            self.assertTrue(2<=x<=5)
            self.assertLessEqual(len(p["tested"]),4)
            self.assertNotEqual(predict(a,x),predict(b,x))
        a,b=universe()[:2]
        self.assertEqual(witness(a,b,set(range(MAX_X+1)),Work(CAP)),(None,None))
        with self.assertRaises(ValueError):
            predict(a,-1)

    def test_all_arms_and_open_world_expansion(self):
        for arm in ARMS:
            for name,m in CASES:
                r=session(arm,name,m)
                expected=("ABSTAIN" if name=="outside-cubic" else
                          "EVALUATION_MISMATCH" if name=="regime-change" else "EVALUATION_MATCH")
                self.assertEqual(r["verification"],expected,(arm,name))
                self.assertIsNot(r["correct_operator"],False)
                self.assertLessEqual(r["spent"],r["budget"])
                self.assertTrue(all(0<=e["x"]<=MAX_X for e in r["trace"]))
                if name=="rational-refutation":
                    self.assertEqual(r["language"][1]["trigger"],"REFUTATION")
                if name=="rational-alias":
                    self.assertEqual(r["language"][1]["trigger"],"OPEN_WORLD_CHECK")
                    self.assertEqual(r["model"][3],0)
                if name=="outside-cubic":
                    self.assertEqual(r["status"],"NO_MODEL")

    def test_budget_and_holdout_isolation(self):
        m=(1,0,1,2)
        initial=tuple((x,predict(m,x)) for x in INITIAL)
        test=tuple((x,predict(m,x)) for x in HOLDOUT)
        def fail(x):
            raise AssertionError("query prohibited")
        r=run(initial,fail,"relation_witness",budget=0)
        self.assertEqual(r["status"],"AMBIGUOUS")
        self.assertIsNone(r["model"])
        self.assertEqual(audit(r,initial,test),"ABSTAIN")
        r=run(initial,fail,"relation_witness",cap=1)
        self.assertEqual(r["status"],"UNRESOLVED_COMPUTATION")
        self.assertIsNone(r["model"])
        self.assertEqual(audit(r,initial,test),"ABSTAIN")
        r=run(initial,lambda x:predict(m,x),"relation_witness")
        self.assertEqual(audit(r,initial,test),"EVALUATION_MATCH")
        changed=tuple((x,y+1) for x,y in test)
        self.assertEqual(audit(r,initial,changed),"EVALUATION_MISMATCH")
        with self.assertRaises(ValueError):
            audit(r,initial,test[:1])

    def test_rehashed_forgery_rejected(self):
        m=(1,0,1,2)
        initial=tuple((x,predict(m,x)) for x in INITIAL)
        test=tuple((x,predict(m,x)) for x in HOLDOUT)
        r=run(initial,lambda x:predict(m,x),"relation_witness")
        def resign(b):
            b["sha256"]=digest({k:v for k,v in b.items() if k!="sha256"})
        for mutate in (
            lambda b:b["trace"][0]["witness"]["difference"].__setitem__(0,999),
            lambda b:b["language"][0].__setitem__("count",999),
            lambda b:b["survivors"].clear(),
        ):
            b=copy.deepcopy(r)
            mutate(b)
            resign(b)
            with self.assertRaises(ValueError):
                audit(b,initial,test)

    def test_benchmark(self):
        r=benchmark(rounds=1)
        self.assertFalse(r["blind"])
        self.assertEqual(len(r["records"]),len(ARMS)*len(CASES))
        for arm in ARMS:
            self.assertEqual(r["summary"][arm]["matches"],8)
            self.assertEqual(r["summary"][arm]["mismatches"],1)
            self.assertEqual(r["summary"][arm]["abstentions"],1)
            self.assertEqual(r["summary"][arm]["wrong_unique_in_class"],0)
