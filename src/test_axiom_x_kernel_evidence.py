import copy
import unittest
from scientia_x.axiom_kernel_evidence import (
    ARMS, catalog, consensus, universe, response, independent_response,
    discover, audit, fault_sensitivity, audit_fault_sensitivity, digest,
)
from scientia_x.axiom_kernel_evidence_benchmark import (
    CASES,DESIGNS,fixture,session,isolated,MEMORY_LIMIT,CPU_LIMIT,
)

class KernelEvidenceTests(unittest.TestCase):
    def test_precheck_and_independent_response(self):
        for case,expected in zip(DESIGNS,(2,3,2)):
            source,entries,targets,_=fixture(case)
            ms=universe(source)
            qs=catalog(source,entries,targets)
            self.assertEqual(len(ms),256)
            self.assertGreaterEqual(sum(q[0]=="kernel" for q in qs),2)
            for q in qs:
                for m in ms:
                    self.assertEqual(response(m,q),independent_response(m,q))
                if q[0]=="kernel":
                    for v in (0,1):
                        ps=tuple(m for m in ms if response(m,q)==v)
                        self.assertTrue(ps)
                        self.assertEqual(consensus(ps,targets),[None]*3)
            m=case[1]
            remaining=tuple(n for n in ms if all(response(n,q)==response(m,q) for q in qs))
            self.assertEqual(sum(v is not None for v in consensus(remaining,targets)),expected)

    def test_controls_cost_and_rank_certificate(self):
        for case in CASES:
            for arm in ARMS:
                for budget in (8,16):
                    r=session(case,arm,budget)
                    self.assertLessEqual(r["report"]["spent"],budget)
                    self.assertEqual(sum(r["counts"].values()),3)
                    self.assertEqual(r["robust_counts"]["mismatches"],0)
                    if case[0]!="corrupted_probe":
                        self.assertEqual(r["counts"]["mismatches"],0)
                        self.assertGreaterEqual(r["report"]["certified_upper_rank"],r["true_rank"])
                    if arm=="entry_only":
                        self.assertEqual(r["counts"]["abstentions"],3)
                        self.assertEqual(r["report"]["certified_upper_rank"],4)

    def test_global_probe_gain_and_corruption(self):
        r=session(DESIGNS[1],"structural",8)
        self.assertEqual(r["counts"]["matches"],2)
        self.assertEqual(r["report"]["certified_upper_rank"],2)
        r=session(CASES[-1],"fixed",16)
        self.assertTrue(r["corrupted"])
        self.assertEqual(r["counts"]["mismatches"],1)
        self.assertEqual(r["robust_counts"]["mismatches"],0)
        self.assertGreater(r["robust_counts"]["abstentions"],0)

    def test_forgery_and_reserved_isolation(self):
        case=DESIGNS[1]
        source,entries,targets,ev=fixture(case)
        r=discover(source,entries,targets,lambda q:response(case[1],q),"structural",8)
        sensitivity=fault_sensitivity(source,entries,targets,r)
        frozen=digest([r,sensitivity])
        self.assertEqual(audit(source,entries,targets,r,ev)["matches"],2)
        flipped=tuple((i,v^1) for i,v in ev)
        self.assertEqual(audit(source,entries,targets,r,flipped)["mismatches"],2)
        audit_fault_sensitivity(source,entries,targets,r,sensitivity,flipped)
        self.assertEqual(digest([r,sensitivity]),frozen)
        bad=copy.deepcopy(r)
        bad["certified_upper_rank"]=0
        bad["sha256"]=digest({k:v for k,v in bad.items() if k!="sha256"})
        with self.assertRaises(ValueError):
            audit(source,entries,targets,bad,ev)
        bad=copy.deepcopy(sensitivity)
        bad["upper_rank"]=0
        bad["sha256"]=digest({k:v for k,v in bad.items() if k!="sha256"})
        with self.assertRaises(ValueError):
            audit_fault_sensitivity(source,entries,targets,r,bad,ev)
        exhausted=discover(source,entries,targets,lambda q:response(case[1],q),"expected",8,cap=1)
        self.assertEqual(exhausted["status"],"UNRESOLVED_PLANNER")
        self.assertIsNone(exhausted["prediction"])

    def test_isolated_limits(self):
        r=isolated(DESIGNS[1],"expected",8)
        self.assertEqual(r["limits"],dict(address_space_bytes=MEMORY_LIMIT,cpu_seconds=CPU_LIMIT))
        self.assertGreater(r["parent_elapsed_ns"],0)

if __name__=="__main__":
    unittest.main()
