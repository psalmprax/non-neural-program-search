import copy
import unittest
from fractions import Fraction
from scientia_x.axiom_active_envelope import (
    ARMS,rank,independent_rank,discover,audit,digest,candidates,predictions,Planner,CAP,
)
from scientia_x.axiom_active_envelope_benchmark import (
    CASES,DESIGNS,fixture,session,isolated,MEMORY_LIMIT,CPU_LIMIT,
)

class ActiveEnvelopeTests(unittest.TestCase):
    def test_rank_and_rank_one_perturbation(self):
        for m in range(1<<16):
            r=rank(m)
            self.assertEqual(r,independent_rank(m))
            if r<=2:
                for i in range(16):
                    self.assertLessEqual(rank(m^(1<<i)),3)

    def test_identifiability_precheck(self):
        for case,expected in zip(DESIGNS,(1,2,3)):
            source,qs,ts,_=fixture(case)
            self.assertEqual(rank(case[1]),3)
            self.assertEqual(predictions(candidates(source),ts),[None]*3)
            full=source+tuple((q,case[1]>>q&1) for q in qs)
            self.assertEqual(sum(v is not None for v in predictions(candidates(full),ts)),expected)
        for case in CASES[3:5]:
            source,qs,ts,_=fixture(case)
            self.assertLessEqual(rank(case[1]),2)
            full=source+tuple((q,case[1]>>q&1) for q in qs)
            self.assertEqual(predictions(candidates(full),ts),[None]*3)

    def test_all_policies_holdouts_and_cost(self):
        for case in CASES:
            source,qs,ts,evaluation=fixture(case)
            for arm in ARMS:
                for budget in (0,3,5):
                    result=session(case,arm,budget)
                    report=result["report"]
                    self.assertLessEqual(report["spent"],budget)
                    self.assertEqual(sum(result["counts"].values()),len(ts))
                    if case[0] in ("low_rank","zero"):
                        self.assertEqual(result["counts"]["abstentions"],3)
                    if rank(case[1])<=3:
                        self.assertEqual(result["counts"]["mismatches"],0)
                    self.assertTrue(all(e["query"] in qs for e in report["trace"]))
                    if budget==0:
                        self.assertEqual(report["trace"],[])

    def test_budget_forgery_and_evaluation_isolation(self):
        case=DESIGNS[-1]
        source,qs,ts,ev=fixture(case)
        def execute(q):
            return case[1]>>q&1
        r=discover(source,qs,ts,execute,"target",5)
        frozen=digest(r)
        self.assertEqual(audit(source,qs,ts,r,ev)["mismatches"],0)
        flipped=tuple((i,v^1) for i,v in ev)
        self.assertEqual(audit(source,qs,ts,r,flipped)["mismatches"],sum(v is not None for v in r["prediction"]))
        self.assertEqual(digest(r),frozen)
        bad=copy.deepcopy(r)
        bad["classes"]=[4]
        bad["sha256"]=digest({k:v for k,v in bad.items() if k!="sha256"})
        with self.assertRaises(ValueError):
            audit(source,qs,ts,bad,ev)
        exhausted=discover(source,qs,ts,execute,"exact",3,cap=1)
        self.assertEqual(exhausted["status"],"UNRESOLVED_PLANNER")
        self.assertIsNone(exhausted["prediction"])
        self.assertEqual(audit(source,qs,ts,exhausted,ev)["abstentions"],3)
        with self.assertRaises(ValueError):
            discover(source,qs+(ts[0],),ts,execute,"target",3)

    def test_expected_policy_independent_small_decision_tree(self):
        # Independent recursion enumerates completions and all possible
        # first queries; check the stated lexicographic expected objective.
        source,qs,ts,_=fixture(DESIGNS[-1])
        ms=candidates(source)
        def brute(models,remaining,budget):
            rows=[m for m,r in models]
            forced=sum(len({m>>i&1 for m in rows})==1 for i in ts)
            base=(Fraction(forced),Fraction(-len({r for m,r in models})),Fraction(0))
            options=[base]
            if budget and forced<len(ts):
                for q in remaining:
                    parts=[[p for p in models if p[0]>>q&1==v] for v in (0,1)]
                    if not all(parts):
                        continue
                    values=[brute(p,tuple(k for k in remaining if k!=q),budget-1) for p in parts]
                    z=tuple(sum(Fraction(len(p),len(models))*v[i] for p,v in zip(parts,values)) for i in range(3))
                    options.append((z[0],z[1],z[2]-1))
            return max(options)
        self.assertEqual(Planner(ts,CAP).expected(ms,qs,2)[0],brute(ms,qs,2))
        r=session(DESIGNS[-1],"expected",5)
        self.assertEqual(r["counts"],dict(matches=3,mismatches=0,abstentions=0))

    def test_isolated_resource_limits(self):
        r=isolated(DESIGNS[-1],"target",5)
        self.assertEqual(r["limits"],dict(address_space_bytes=MEMORY_LIMIT,cpu_seconds=CPU_LIMIT))
        self.assertGreater(r["parent_elapsed_ns"],0)

if __name__=="__main__":
    unittest.main()
