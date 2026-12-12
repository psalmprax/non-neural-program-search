import copy
import random
import unittest
from itertools import product, permutations

from scientia_x.axiom_partial_structure import ARMS,learn,audit,digest,independent_support
from scientia_x.axiom_partial_structure_benchmark import (
    FAMILIES,fixture,session,isolated,MEMORY_LIMIT,CPU_LIMIT,
)

class PartialStructureTests(unittest.TestCase):
    def test_exact_completion_against_brute_force(self):
        rng=random.Random(310)
        # Entire 3x3 universe: rank <=2 iff determinant is zero.
        matrices=[]
        for bits in product((0,1),repeat=9):
            if sum(bits[p[0]]*bits[3+p[1]]*bits[6+p[2]] for p in permutations(range(3)))%2==0:
                matrices.append(tuple(tuple(bits[3*i:3*i+3]) for i in range(3)))
        for _ in range(24):
            partial=tuple(tuple(rng.choice((0,1,None,None)) for _ in range(3)) for _ in range(3))
            consistent=[m for m in matrices if all(v is None or v==m[i][j]
                         for i,r in enumerate(partial) for j,v in enumerate(r))]
            expected=None if not consistent else [[
                consistent[0][i][j] if all(m[i][j]==consistent[0][i][j] for m in consistent) else None
                for j in range(3)] for i in range(3)]
            self.assertEqual(independent_support(partial),expected)
            for arm in ARMS[1:]:
                self.assertEqual(learn(partial,arm)["prediction"],expected)

    def test_controls_and_matched_predictions(self):
        for name in FAMILIES:
            partial,evaluation=fixture(name)
            reports=[session(a,partial,evaluation) for a in ARMS[1:]]
            self.assertTrue(all(r["report"]["prediction"]==reports[0]["report"]["prediction"] for r in reports))
            counts=reports[0]["counts"]
            self.assertEqual(sum(counts.values()),len(evaluation))
            if name=="cross_rank2":
                self.assertEqual(counts,dict(matches=16,mismatches=0,abstentions=0))
                self.assertGreater(len(reports[-1]["report"]["trace"]),0)
            elif name=="ambiguous":
                self.assertGreater(counts["abstentions"],0)
            elif name=="observed_rank3":
                self.assertEqual(reports[0]["report"]["status"],"NO_MODEL")
            elif name=="hidden_regime_shift":
                self.assertEqual(counts["mismatches"],1)
            else:
                self.assertEqual(counts["mismatches"],0)
            self.assertEqual(session("unconstrained",partial,evaluation)["counts"]["abstentions"],len(evaluation))

    def test_holdout_and_budget_isolation(self):
        partial,evaluation=fixture("cross_rank2")
        a=session("relations",partial,evaluation)
        b=session("relations",partial,tuple((i,j,1-v) for i,j,v in evaluation))
        self.assertEqual(a["report"],b["report"])
        self.assertEqual(b["counts"]["mismatches"],len(evaluation))
        for arm in ARMS[1:]:
            r=learn(partial,arm,cap=1)
            self.assertEqual(r["status"],"UNRESOLVED_BUDGET")
            self.assertIsNone(r["prediction"])
            self.assertEqual(audit(partial,r,evaluation)["abstentions"],len(evaluation))
        with self.assertRaises(ValueError):
            audit(partial,a["report"],evaluation[:-1])

    def test_semantic_forgery(self):
        partial,evaluation=fixture("cross_rank2")
        r=learn(partial,"relations")
        def resign(x):
            x["sha256"]=digest({k:v for k,v in x.items() if k!="sha256"})
        bad=copy.deepcopy(r)
        bad["trace"][0]["value"]^=1
        resign(bad)
        with self.assertRaises(ValueError):
            audit(partial,bad,evaluation)
        bad=copy.deepcopy(r)
        i,j,_=evaluation[0]
        bad["prediction"][i][j]^=1
        resign(bad)
        with self.assertRaises(ValueError):
            audit(partial,bad,evaluation)

    def test_missing_data_and_resource_caps(self):
        partial=((None,)*3,)*3
        self.assertEqual(learn(partial,"relations")["prediction"],[[None]*3 for _ in range(3)])
        with self.assertRaises(ValueError):
            learn(((True,0,1),(0,1,1),(0,0,0)),"relations")
        partial,evaluation=fixture("cross_rank2")
        r=isolated("relations",partial,evaluation)
        self.assertEqual(r["limits"],dict(address_space_bytes=MEMORY_LIMIT,cpu_seconds=CPU_LIMIT))
        self.assertEqual(r["counts"]["matches"],16)

if __name__=="__main__":
    unittest.main()
