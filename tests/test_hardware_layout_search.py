from scientia_x.hardware_layout_search import search,score
import unittest
class Layout(unittest.TestCase):
    def test_exact_budget(self):
        c=[[abs(i-j) for j in range(8)] for i in range(8)]
        e=[(0,1,3),(1,2,2),(2,3,1)]
        a=search(e,c,range(8),4,19,1000,[0,7,1,6])
        self.assertEqual(a,search(e,c,range(8),4,19,1000,[0,7,1,6]))
        self.assertEqual(a["cost"],score(a["mapping"],e,c))
        self.assertLess(a["cost"],a["initial_cost"])
        with self.assertRaises(ValueError):score([0,0,1,2],e,c)
