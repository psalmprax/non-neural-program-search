import copy
import unittest
from itertools import product, combinations_with_replacement
from scientia_x.axiom_robust_evidence import (
    ARMS, CAP, Planner, acquire, audit, prepare, distance_bounds, digest,
)
from scientia_x.axiom_kernel_evidence import independent_response
from scientia_x.axiom_kernel_evidence_benchmark import fixture
from scientia_x.axiom_robust_evidence_benchmark import FAMILIES, session, isolated
from scientia_x.axiom_partial_structure_benchmark import MEMORY_LIMIT, CPU_LIMIT

class RobustEvidenceTests(unittest.TestCase):
    def evidence(self,case):
        source,entries,targets,evaluation=fixture(case)
        m=case[1]
        values=tuple(m>>i&1 for i in entries)
        return source,entries,targets,values,evaluation

    def test_distance_precheck_and_repetition_attainability(self):
        for case,expected in zip(FAMILIES,(2,3,2,0,3)):
            source,entries,targets,values,_=self.evidence(case)
            ms,qs=prepare(source,entries,targets,values)
            m=case[1]
            self.assertEqual(len(ms),8)
            distances=distance_bounds(ms,qs,targets,m)
            self.assertEqual(sum(d>=1 for d in distances),expected)
            # Independent schedule feasibility check, using actual scalar
            # responses and all matrices disagreeing on each reserved bit.
            best=0
            for n in range(7):
                for schedule in combinations_with_replacement(qs,n):
                    guaranteed=sum(all(sum(independent_response(m,("kernel",q))!=
                        independent_response(other,("kernel",q)) for q in schedule)>=3
                        for other in ms if (m>>i&1)!=(other>>i&1)) for i in targets)
                    best=max(best,guaranteed)
            self.assertEqual(best,expected)

    def test_exact_planner_against_independent_small_recursion(self):
        source,entries,targets,values,_=self.evidence(FAMILIES[1])
        ms,qs=prepare(source,entries,targets,values)
        p=Planner(ms,qs,targets,3,CAP)
        def brute(state,depth):
            matrices={m for m,f in state}
            cov=sum(len({m>>i&1 for m in matrices})==1 for i in targets)
            n=len(state)
            best=(n*cov,0)
            if depth==3 or cov==len(targets):
                return best
            for q in qs:
                groups=[[item for item in state if
                    independent_response(item[0],("kernel",q))^int(item[1]==depth)==r]
                    for r in (0,1)]
                if not all(groups):
                    continue
                a,b=(brute(g,depth+1) for g in groups)
                best=max(best,(a[0]+b[0],a[1]+b[1]-n))
            return best
        self.assertEqual(p.exact(p.initial,0)[0],brute(p.initial,0))
        self.assertGreaterEqual(p.fixed("fixed_exact")[0],p.fixed("triple")[0])
        self.assertGreaterEqual(p.exact(p.initial,0)[0],p.fixed("fixed_exact")[0])

    def test_all_policies_and_fault_locations(self):
        for arm in ARMS:
            r=session(FAMILIES[1],arm,3)
            self.assertEqual(len(r["records"]),4)
            self.assertTrue(all(x["counts"]["mismatches"]==0 for x in r["records"]))
            self.assertTrue(all(x["report"]["spent"]<=17 for x in r["records"]))
        r=session(FAMILIES[1],"triple",6)
        self.assertTrue(all(x["counts"]["matches"]==3 for x in r["records"]))

    def test_fail_closed_and_forgery(self):
        source,entries,targets,values,ev=self.evidence(FAMILIES[1])
        m=FAMILIES[1][1]
        measure=lambda q:independent_response(m,("kernel",q))
        r=acquire(source,entries,targets,values,measure,"adaptive_exact",3,cap=1)
        self.assertEqual(r["status"],"UNRESOLVED_PLANNER")
        self.assertIsNone(r["prediction"])
        self.assertEqual(audit(source,entries,targets,values,r,ev)["abstentions"],3)
        r=acquire(source,entries,targets,values,measure,"triple",6)
        self.assertEqual(audit(source,entries,targets,values,r,ev)["matches"],3)
        bad=copy.deepcopy(r)
        bad["prediction"][0]^=1
        bad["sha256"]=digest({k:v for k,v in bad.items() if k!="sha256"})
        with self.assertRaises(ValueError):
            audit(source,entries,targets,values,bad,ev)
        frozen=digest(r)
        self.assertEqual(audit(source,entries,targets,values,r,tuple((i,v^1) for i,v in ev))["mismatches"],3)
        self.assertEqual(digest(r),frozen)

    def test_worker_limits(self):
        r=isolated(FAMILIES[1],"adaptive_exact",3)
        self.assertEqual(r["limits"],dict(address_space_bytes=MEMORY_LIMIT,cpu_seconds=CPU_LIMIT))
        self.assertGreater(r["parent_elapsed_ns"],0)

if __name__=="__main__":
    unittest.main()
