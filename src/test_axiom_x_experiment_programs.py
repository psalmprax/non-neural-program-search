import copy
import unittest
from itertools import combinations
from scientia_x.axiom_experiment_programs import (
    H,Q,ARMS,Planner,precheck,parity,execute,audit,verify_program,digest,
)
from scientia_x.axiom_experiment_programs_benchmark import session,benchmark,cases

class ExperimentProgramTests(unittest.TestCase):
    def test_precheck_nontrivial_depth_and_fixed_code_optimality(self):
        for errors,expected in ((0,(3,3)),(1,(6,9))):
            result=precheck(errors)
            self.assertEqual((result["min_fixed_queries"],result["min_fixed_cost"]),expected)
            valid=[]
            for n in range(1,8):
                for qs in combinations(Q,n):
                    words=[tuple(parity(h,q) for q in qs) for h in H]
                    if min(sum(a!=b for a,b in zip(u,v)) for u,v in combinations(words,2))>2*errors:
                        valid.append((len(qs),sum(q.bit_count() for q in qs)))
            self.assertEqual((min(n for n,_ in valid),min(c for _,c in valid)),expected)
        self.assertFalse(precheck(1)["cheap_singletons_sufficient"])
    def test_compiled_program_certificate_and_exhaustive_noise(self):
        for errors in (0,1):
            p=Planner(errors)
            program=p.compile()
            certificate=verify_program(program,errors)
            self.assertEqual(certificate["worst_cost"],p.optimal(255,0,0)[0])
            self.assertEqual(certificate["worst_cost"],3 if errors==0 else 9)
            for h,flip in cases(errors):
                calls=[]
                def measure(q):
                    r=parity(h,q)^int(len(calls)==flip)
                    calls.append(q)
                    return r
                r=execute("compiled_exact",errors,measure,certificate["worst_cost"],program)
                self.assertEqual(audit(r,h),"EVALUATION_MATCH")
                self.assertEqual(r["model"],h)
                self.assertEqual(calls,[e["query"] for e in r["trace"]])
    def test_compiled_and_cached_exact_same_decisions(self):
        for errors in (0,1):
            a=session("compiled_exact",errors)
            b=session("cached_exact",errors)
            c=session("online_exact",errors)
            self.assertEqual([r["trace"] for r in a["records"]],[r["trace"] for r in b["records"]])
            self.assertEqual([r["trace"] for r in a["records"]],[r["trace"] for r in c["records"]])
            self.assertTrue(all(r["verification"]=="EVALUATION_MATCH" for r in b["records"]))
    def test_budget_and_reserved_mismatch(self):
        p=Planner(1).compile()
        r=execute("compiled_exact",1,lambda q:parity(3,q),1,p)
        self.assertEqual(audit(r,3),"ABSTAIN")
        self.assertIsNone(r["model"])
        r=execute("online_exact",1,lambda q:parity(3,q),9,cap=1)
        self.assertEqual(r["status"],"UNRESOLVED_PLANNER")
        self.assertEqual(audit(r,3),"ABSTAIN")
        r=execute("compiled_exact",1,lambda q:parity(3,q),9,p)
        self.assertEqual(audit(r,2),"EVALUATION_MISMATCH")
    def test_tampering(self):
        p=Planner(0).compile()
        bad=copy.deepcopy(p)
        bad["branches"][0]={"model":7}
        with self.assertRaises(ValueError):
            verify_program(bad,0)
        r=execute("compiled_exact",0,lambda q:parity(3,q),3,p)
        r["trace"][0]["after"]+=1
        r["sha256"]=digest({k:v for k,v in r.items() if k!="sha256"})
        with self.assertRaises(ValueError):
            audit(r,3)
    def test_all_arms_and_controls(self):
        b=benchmark(rounds=1)
        self.assertFalse(b["blind"])
        self.assertEqual(len(b["sessions"]),len(ARMS)*2)
        for arm in ARMS:
            for errors in (0,1):
                s=b["summary"][str(errors)][arm]
                self.assertEqual(s["mismatches"],0)
                self.assertEqual(s["matches"]+s["abstentions"],len(cases(errors)))
        self.assertEqual(b["controls"]["reserved_shift"],"EVALUATION_MISMATCH")
        self.assertEqual(b["controls"]["low_budget"],"ABSTAIN")
