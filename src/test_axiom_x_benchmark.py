import unittest
from scientia_x.axiom_benchmark import Task,run,fixtures

class BenchmarkTests(unittest.TestCase):
    def test_public_controls(self):
        for t in fixtures():
            a,b=run(t,"exact"),run(t,"qr")
            self.assertEqual(a["task_sha256"],b["task_sha256"])
            self.assertFalse(a["blind"])
            if t.name in ("affine","quadratic","nested"):
                self.assertEqual(a["rmse"],0)
                self.assertLess(b["rmse"],1e-8)
            if t.name in ("insufficient","contradictory"):
                self.assertIsNone(a["rmse"])
    def test_overlap(self):
        with self.assertRaises(ValueError):
            run(Task("bad",1,((0,1),(1,2)),((1,2),)),"qr")
