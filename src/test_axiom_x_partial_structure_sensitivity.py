import copy
import unittest
from scientia_x.axiom_partial_structure import Work,CAP,digest,learn
from scientia_x.axiom_partial_structure_benchmark import FAMILIES,fixture,MEMORY_LIMIT,CPU_LIMIT
from scientia_x.axiom_partial_structure_sensitivity import (
    rref_spaces,independent_spaces,learn_sensitivity,audit_sensitivity,benchmark,isolated_benchmark,
)

class RankSensitivityTests(unittest.TestCase):
    def test_complete_subspaces_and_unique_bases(self):
        for width in (3,4,6):
            for rank in (1,2,3):
                spaces=[frozenset(s) for s in rref_spaces(width,rank,Work(CAP))]
                self.assertEqual(len(spaces),len(set(spaces)))
                self.assertEqual(set(spaces),independent_spaces(width,rank))
        self.assertEqual(len(independent_spaces(6,2)),651)
        self.assertEqual(len(independent_spaces(6,3)),1395)

    def test_rank_sensitivity_and_matched_narrow_control(self):
        for name in FAMILIES:
            partial,evaluation=fixture(name)
            r=learn_sensitivity(partial)
            self.assertEqual(r["status"],"COMPLETE_BOUNDED")
            self.assertEqual(r["results"][1]["prediction"],learn(partial,"rowspace")["prediction"])
            self.assertEqual(audit_sensitivity(partial,r,evaluation),
                dict(matches=0,mismatches=0,abstentions=len(evaluation)))
            if name=="observed_rank3":
                self.assertEqual(r["results"][1]["feasible_subspaces"],0)
                self.assertGreater(r["results"][2]["feasible_subspaces"],0)

    def test_budget_and_forgery(self):
        partial,evaluation=fixture("hidden_regime_shift")
        r=learn_sensitivity(partial,cap=1)
        self.assertEqual(r["status"],"UNRESOLVED_BUDGET")
        self.assertEqual(audit_sensitivity(partial,r,evaluation)["abstentions"],len(evaluation))
        r=learn_sensitivity(partial)
        bad=copy.deepcopy(r)
        bad["robust_prediction"]=bad["results"][1]["prediction"]
        bad["sha256"]=digest({k:v for k,v in bad.items() if k!="sha256"})
        with self.assertRaises(ValueError):
            audit_sensitivity(partial,bad,evaluation)
        with self.assertRaises(ValueError):
            audit_sensitivity(partial,r,evaluation[:-1])

    def test_full_rank_identity_and_public_benchmark(self):
        matrix=((1,0,0),(0,1,0),(0,0,1))
        r=learn_sensitivity(matrix)
        self.assertIsNone(r["results"][0]["prediction"])
        self.assertIsNone(r["results"][1]["prediction"])
        self.assertEqual(r["robust_prediction"],[list(x) for x in matrix])
        self.assertEqual(audit_sensitivity(matrix,r,()),dict(matches=0,mismatches=0,abstentions=0))
        b=isolated_benchmark()
        self.assertEqual(sum(r["counts"]["abstentions"] for r in b["results"].values()),107)
        self.assertEqual(b["resource_limits"],dict(address_space_bytes=MEMORY_LIMIT,cpu_seconds=CPU_LIMIT))
        self.assertGreater(b["parent_elapsed_ns"],0)

if __name__=="__main__":
    unittest.main()
