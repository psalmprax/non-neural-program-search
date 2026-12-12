"""014: public control and exhaustive finite-code validation."""
import copy
import unittest
from scientia_x.axiom_operator_synthesis import (
    acquire,audit,admissible,anf_terms,catalog,decode,distance,evaluate_terms,
    signature,synthesize,digest,
)
from scientia_x.axiom_kernel_evidence_benchmark import fixture
from scientia_x.axiom_robust_evidence_benchmark import FAMILIES

class OperatorSynthesisTests(unittest.TestCase):
    def test_catalog_and_compilation(self):
        self.assertEqual(len(catalog("nonlinear")),32)
        for t in catalog("nonlinear"):
            self.assertTrue(admissible(t))
            for x in range(8):
                self.assertEqual(evaluate_terms(anf_terms(t),x),t>>x&1)

    def test_matched_controls_and_lower_bounds(self):
        for n in range(1,6):
            self.assertEqual(synthesize("nonlinear",n)[0],"IMPOSSIBLE_PACKING_BOUND")
        for n in (6,7):
            self.assertEqual(synthesize("parity",n)[0],"IMPOSSIBLE_PARITY_BOUND")
        for arm,n in (("nonlinear",6),("parity",8),("unrestricted_parity",6)):
            status,s,work=synthesize(arm,n)
            self.assertEqual(status,"CERTIFIED_DISTANCE")
            self.assertEqual(len(s),n)
            self.assertGreaterEqual(distance(s),3)
            self.assertTrue(all(t in catalog(arm) for t in s))
        self.assertEqual(synthesize("nonlinear",6,1)[0],"UNRESOLVED_BUDGET")

    def test_all_assignments_and_fault_positions(self):
        for arm,n in (("nonlinear",6),("parity",8),("unrestricted_parity",6)):
            _,s,_=synthesize(arm,n)
            for x in range(8):
                for f in range(-1,n):
                    received=[v^int(i==f) for i,v in enumerate(signature(s,x))]
                    self.assertEqual(decode(s,received),[x>>i&1 for i in range(3)])

    def test_public_matrix_envelope_and_audit(self):
        for case in FAMILIES:
            source,entries,targets,evaluation=fixture(case)
            m=case[1]
            values=tuple(m>>i&1 for i in entries)
            x=sum((m>>i&1)<<j for j,i in enumerate(targets))
            for f in range(-1,6):
                calls=[]
                def measure(terms):
                    v=evaluate_terms(terms,x)^int(len(calls)==f)
                    calls.append(terms)
                    return v
                r=acquire(source,entries,targets,values,measure,"nonlinear",6)
                self.assertEqual(r["prediction"],[v for i,v in evaluation])
                self.assertEqual(audit(source,entries,targets,values,r),r["prediction"])
                self.assertEqual(r["spent"],29)
                self.assertEqual(len(calls),6)
            bad=copy.deepcopy(r)
            bad["prediction"][0]^=1
            bad["sha256"]=digest({k:v for k,v in bad.items() if k!="sha256"})
            with self.assertRaises(ValueError):
                audit(source,entries,targets,values,bad)

    def test_budget_abstention_no_measurement(self):
        source,entries,targets,_=fixture(FAMILIES[0])
        values=tuple(FAMILIES[0][1]>>i&1 for i in entries)
        def forbidden(terms):
            self.fail("no measurement allowed without certified design")
        r=acquire(source,entries,targets,values,forbidden,"nonlinear",6,cap=1)
        self.assertEqual(r["status"],"UNRESOLVED_BUDGET")
        self.assertEqual(r["prediction"],[None]*3)
        self.assertEqual(audit(source,entries,targets,values,r),[None]*3)

if __name__=="__main__":
    unittest.main()
