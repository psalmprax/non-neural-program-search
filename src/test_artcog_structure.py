"""Focused sidecar controls; runnable with unittest or pytest."""
import itertools
import unittest
from scientia_x.artcog_structure import evaluate_tree, evaluate_shared, _bits, _ranking, _case, self_test
from scientia_x.proposers import evaluate_expression

class StructuralReuseTests(unittest.TestCase):
    def assert_parity(self, expressions, rows):
        tree=evaluate_tree(expressions,rows)
        shared=evaluate_shared(expressions,rows)
        self.assertEqual([[ _bits(v) for v in x] for x in tree],[[ _bits(v) for v in x] for x in shared])
        for expr, vals in zip(expressions,tree):
            for row, actual in zip(rows,vals):
                try:
                    expected=evaluate_expression(expr,row)
                except (ArithmeticError, KeyError, ValueError) as e:
                    expected=("error",type(e).__name__)
                self.assertEqual(_bits(actual),_bits(expected))
    def test_repeated_subtrees(self):
        e=("mul",("var","x"),("const",2))
        info={}
        evaluate_shared([e,e], [{"x":2}],statistics_out=info)
        self.assertEqual(info["unique_nodes"],3)
        self.assertGreater(info["cache_hits"],0)
        self.assert_parity([e,e],[{"x":3}])
    def test_binding_order_and_stale_batch(self):
        x,y=("var","x"),("var","y")
        exprs=[("sub",x,y),("sub",y,x)]
        self.assert_parity(exprs,[{"x":3,"y":1},{"x":1,"y":3}])
        self.assertEqual(evaluate_shared(exprs,[{"x":7,"y":4}]),((3.0,),(-3.0,)))
    def test_signed_zero_types_and_overflow(self):
        exprs=[("const",0.0),("const",-0.0),("const",0),("mul",("const",1e308),("const",1e308)),("var","absent")]
        self.assert_parity(exprs,[{}])
    def test_unsupported(self):
        for arm in (evaluate_tree,evaluate_shared):
            for expr in (("div",("const",1),("const",2)),("add",("const",1)),("const",True)):
                with self.assertRaises(ValueError):
                    arm([expr],[{}])
    def test_rank_and_fixture(self):
        for sharing in (0,.25,.5,.9):
            exprs,rows,targets=_case(7,sharing,8,8)
            self.assert_parity(exprs,rows)
            self.assertEqual(_ranking(evaluate_tree(exprs,rows),targets),_ranking(evaluate_shared(exprs,rows),targets))
        self.assertTrue(self_test()["checks_passed"])
if __name__=="__main__":
    unittest.main()
