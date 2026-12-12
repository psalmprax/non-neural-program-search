import unittest
from fractions import Fraction
from scientia_x.axiom_baselines import interpolate,evaluate

class BaselineTests(unittest.TestCase):
    def test_exact_and_rational(self):
        for a,b,c in [(1,1,0),(-3,2,7),(0,0,9),(0,-2,1)]:
            r=interpolate([(x,a*x*x+b*x+c) for x in [-3,0,2,4]])
            self.assertEqual(r.status,"CONSISTENT")
            self.assertEqual(r.coefficients,(c,b,a))
            self.assertEqual(evaluate(r.coefficients,9),81*a+9*b+c)
        self.assertEqual(interpolate([(0,0),(1,0),(2,1)]).coefficients,(0,Fraction(-1,2),Fraction(1,2)))
    def test_negative_controls(self):
        self.assertEqual(interpolate([(0,0),(0,1)]).status,"CONTRADICTORY")
        self.assertEqual(interpolate([(0,0),(1,1)]).status,"INSUFFICIENT")
        self.assertEqual(interpolate([(x,x**3) for x in range(4)]).status,"NO_CONSISTENT_POLYNOMIAL")
    def test_nested_concept_baseline(self):
        f=lambda x:x*(x+1)
        r=interpolate([(x,f(f(x))) for x in range(5)],degree=4)
        self.assertEqual(r.status,"CONSISTENT")
        self.assertEqual(evaluate(r.coefficients,7),f(f(7)))
