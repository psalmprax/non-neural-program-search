import random
import unittest
from scientia_x.artcog_structure import evaluate_tree, evaluate_shared, _bits, _ranking, _case
from scientia_x.artcog_liveness import evaluate_live
from scientia_x.proposers import evaluate_expression

def bits(values): return tuple(tuple(map(_bits, col)) for col in values)

class LivenessTests(unittest.TestCase):
    def test_seeded_rank_parity(self):
        for seed in range(10):
            for s in (0,.25,.5,.9):
                p,r,t=_case(seed,s,16,24)
                base=evaluate_tree(p,r); info={}; candidate=evaluate_live(p,r,statistics_out=info)
                self.assertEqual(bits(base),bits(candidate))
                self.assertEqual(_ranking(base,t),_ranking(candidate,t))
                self.assertEqual(info['route'],'live_dag')
                self.assertLessEqual(info['peak_retained_columns'],info['unique_nodes'])
    def test_independent_production_random(self):
        rng=random.Random(92103)
        def make(depth):
            if not depth or rng.randrange(4)==0: return rng.choice([('var','x'),('var','y'),('const',-0.),('const',1),('const',1e308)])
            return (rng.choice(['add','sub','mul']),make(depth-1),make(depth-1))
        rows=[{'x':-0.,'y':3.},{'x':1e308},{'x':0.,'y':-1.},{'x':float('nan'),'y':2.}]
        for _ in range(100):
            p=[make(4) for _ in range(6)]
            expected=[]
            for expr in p:
                col=[]
                for row in rows:
                    try: col.append(evaluate_expression(expr,row))
                    except (ArithmeticError,KeyError,ValueError) as e: col.append(('error',type(e).__name__))
                expected.append(col)
            self.assertEqual(bits(expected),bits(evaluate_live(p,rows)))
    def test_error_fallback_preserves_order(self):
        p=[('add',('var','missing'),('mul',('const',1e308),('const',1e308))),('const',-0.0),('const',0.0)]
        info={}; self.assertEqual(bits(evaluate_live(p,[{}],statistics_out=info)),bits(evaluate_tree(p,[{}])))
        self.assertEqual(info['route'],'tree_fallback')
    def test_duplicate_use_and_batch_isolation(self):
        x=('var','x'); root=('mul',x,x); p=[root,root,('add',root,x)]
        self.assertEqual(evaluate_live(p,[{'x':2}]),((4.,),(4.,),(6.,)))
        self.assertEqual(evaluate_live(p,[{'x':3}]),((9.,),(9.,),(12.,)))
    def test_empty_and_malformed(self):
        self.assertEqual(evaluate_live([],[]),())
        self.assertEqual(evaluate_live([('const',1)],[]),((),))
        with self.assertRaises(ValueError): evaluate_live([('div',('const',1),('const',2))],[{}])
