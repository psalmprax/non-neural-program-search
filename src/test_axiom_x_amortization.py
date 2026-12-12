import random
import unittest
from unittest.mock import patch
from scientia_x.axiom_factor_cache import ARMS, FactorCache, cached_solve
from scientia_x.axiom_obstruction import Work
from scientia_x.axiom_obstruction_transfer import FULL, BASE, fit, CAP
from scientia_x.axiom_obstruction_transfer_benchmark import points, observations, sources
from scientia_x.axiom_amortization_benchmark import stream, session, benchmark, PREFIXES

class FactorCacheTests(unittest.TestCase):
    def test_exact_equivalence_with_changed_rhs_and_permutations(self):
        cache=FactorCache()
        rng=random.Random(301)
        for i in range(12):
            rows=list(observations(points(3),((0,2,i+1),(3,3,-i)),i))
            rng.shuffle(rows)
            expected=fit(rows,FULL,Work(CAP))
            self.assertEqual(cache.fit(rows,FULL,Work(CAP)),expected)
        self.assertEqual((cache.hits,cache.misses),(11,1))

    def test_rank_deficiency_and_inconsistency_with_same_design(self):
        cache=FactorCache()
        rows=observations(points(),(),1)
        extra=((2,2,2,2),21)
        clean=rows+(extra,)
        dirty=rows+((extra[0],22),)
        for data in (clean,dirty,rows[:3]):
            self.assertEqual(cache.fit(data,FULL,Work(CAP)),fit(data,FULL,Work(CAP)))
        self.assertEqual(cache.fit(clean,FULL,Work(CAP))[0],"CONSISTENT")
        self.assertEqual(cache.fit(dirty,FULL,Work(CAP))[0],"INCONSISTENT")
        self.assertEqual(cache.fit(rows[:3],FULL,Work(CAP))[0],"AMBIGUOUS")
        self.assertGreaterEqual(cache.hits,1)

    def test_cache_bounds_and_basis_isolation(self):
        cache=FactorCache(2)
        rows=observations(points(),(),1)
        for keys in (FULL,((),)+BASE,((),)+BASE+((0,2),)):
            cache.fit(rows,keys,Work(CAP))
        self.assertEqual((len(cache.entries),cache.evictions),(2,1))
        cache.fit(rows,FULL,Work(CAP))
        self.assertEqual(cache.misses,4)
        for invalid in (0,17,True):
            with self.assertRaises(ValueError):
                FactorCache(invalid)

    def test_budget_failure_does_not_cache_partial_factorization(self):
        rows=observations(points(),(),0)
        cache=FactorCache()
        with patch("scientia_x.axiom_factor_cache.CAP",1):
            report=cached_solve(rows,"cached_full",cache)
        self.assertEqual(report["status"],"UNRESOLVED_BUDGET")
        self.assertIsNone(report["coefficients"])
        self.assertEqual(len(cache.entries),0)

    def test_stream_controls_and_holdout_isolation(self):
        tasks=tuple(stream(101,"repeated_design"))
        a=session("cached_full",sources(),tasks)
        b=session("cached_obstruction",sources(),tasks)
        c=session("cached_successful",sources(),tasks)
        self.assertEqual(b["selected"],[[0,2],[1,3]])
        self.assertEqual(b["selected"],c["selected"])
        expected=["EVALUATION_MATCH"]*5+["EVALUATION_MISMATCH","ABSTAIN","ABSTAIN"]
        for report in (a,b,c):
            self.assertEqual([r["verification"] for r in report["records"]],expected*8)
            self.assertEqual([p["n"] for p in report["prefixes"]],list(PREFIXES))
            self.assertGreater(report["prefixes"][-1]["hits"],0)
            self.assertGreaterEqual(report["prefixes"][0]["cpu_ns"],report["acquisition_cpu_ns"])
        changed=tuple((name,train,tuple((x,y+1) for x,y in test)) for name,train,test in tasks)
        d=session("cached_obstruction",sources(),changed)
        self.assertEqual(b["memory"],d["memory"])
        self.assertEqual([r["coefficients"] for r in b["records"]],
                         [r["coefficients"] for r in d["records"]])
        self.assertEqual(d["records"][0]["verification"],"EVALUATION_MISMATCH")

    def test_all_arms_paired_coverage(self):
        r=benchmark(rounds=1,seeds=(101,))
        self.assertFalse(r["blind"])
        self.assertEqual(len(r["sessions"]),2*len(ARMS))
        for regime,results in r["gates"].items():
            for n,g in results.items():
                self.assertTrue(g["matched_outcomes"],(regime,n))
                self.assertGreater(g["median_ratio_to_fastest_control"],0)
        self.assertGreater(r["summary"]["repeated_design"]["64"]["cached_full"]["median_hits"],0)
        self.assertEqual(r["summary"]["changing_design"]["64"]["cached_full"]["median_hits"],0)
