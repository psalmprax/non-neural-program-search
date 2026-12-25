import unittest,random
from scientia_x.affine_conjecture import affine_fit,affine_value,discover,tree_value
from scientia_x.support_conjectures import conjectures

class AffineConjectureTests(unittest.TestCase):
    def test_exact_affine_and_refutation(self):
        r=random.Random(23);m=[r.randrange(256) for _ in range(7)]
        pairs=[(x,m[0]^__import__('functools').reduce(int.__xor__,(m[j+1] for j in range(6) if x>>j&1),0)) for x in range(64)]
        fit=affine_fit(pairs,range(6));self.assertTrue(all(affine_value(fit,x)==y for x,y in pairs))
        self.assertIsNone(affine_fit([(0,0),(1,0),(2,0),(3,1)],range(2)))
    def test_search_replays(self):
        tb={x:(x*x)^x for x in range(32)}
        tree,r=discover(tb,5,trials=8);self.assertEqual(len(r),8)
        self.assertTrue(all(tree_value(tree,x)==y for x,y in tb.items()))
    def test_conjectures(self):
        from math import comb
        def obs(m,t):
            c=[0]*(t+1)
            for w in range(t,0,-1):c[w]=1^(sum(c[k]*comb(m-w,k-w) for k in range(w+1,t+1))&1)
            return c
        rows=conjectures([(3,2),(4,2),(5,3),(7,3)],[(4095,35)],obs)
        self.assertIsNotNone(rows[0]['counterexample'])
        self.assertEqual(rows[3]['holdout_checked'],1)
        self.assertIsNone(rows[3]['counterexample'])
if __name__=='__main__':unittest.main()
