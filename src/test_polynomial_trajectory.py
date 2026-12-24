from unittest import TestCase
from scientia_x.polynomial_trajectory import infer,state_at


class InferenceTests(TestCase):
    def test_signed_coupled_coordinates(self):
        coefficients=infer([[3-i,i**3-2*i] for i in range(16)])
        self.assertEqual(state_at(coefficients,1000),[-997,1000**3-2000])
        with self.assertRaises(ValueError):
            infer([[2**i] for i in range(16)])
