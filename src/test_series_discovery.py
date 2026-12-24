from unittest import TestCase
from scientia_x.series_discovery import partitions, discover, evaluate, coefficients


class SeriesTests(TestCase):
    def test_discovery_and_extrapolation(self):
        observed=partitions(128)
        model=discover(observed)
        self.assertEqual(evaluate(model,512),partitions(512))
        self.assertEqual(sum(v!=0 for v in coefficients(model,4096)),105)

    def test_invalid_series(self):
        with self.assertRaises(ValueError):
            discover([1]*12)
        with self.assertRaises(ValueError):
            discover([1]+[0]*128)
        with self.assertRaises(ValueError):
            coefficients((),4096)
