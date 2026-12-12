import unittest
from scientia_x.axiom_regression import fit

class RegressionTests(unittest.TestCase):
    def test_exact_scaled(self):
        for degree in (0,1,2,4):
            f=lambda x:sum((j+1)*x**j for j in range(degree+1))
            r=fit([(x,f(x)) for x in range(-5,6)],degree)
            self.assertAlmostEqual(r.predict(6),f(6),places=7)
            self.assertLess(r.rss,1e-15)
    def test_noisy_and_invalid(self):
        r=fit([(x,2*x+1+(-1)**x*.1) for x in range(10)],1)
        self.assertAlmostEqual(r.predict(4.5),10,places=8)
        self.assertGreater(r.rss,0)
        for points in ([(1,2)]*4,[(0,1),(1,float("nan"))]):
            with self.assertRaises(ValueError):
                fit(points,1)
