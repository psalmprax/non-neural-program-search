import unittest
from scientia_x.quantum_basis import frontier,basis_signature,order_neighbours
class QuantumBasisTests(unittest.TestCase):
    def test_bounded_unique(self):
        x=frontier(3,30,7)
        self.assertEqual(len(x),len({basis_signature(p,3) for p,_ in x}))
        self.assertEqual(x,frontier(3,30,7))
    def test_order(self):
        for x in order_neighbours(tuple(range(12)),7,20):self.assertEqual(sorted(x),list(range(12)))
