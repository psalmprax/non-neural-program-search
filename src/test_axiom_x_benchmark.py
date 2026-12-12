import os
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
    @unittest.skipUnless(os.environ.get("AXIOM_X_SEARCH"),"native binary unavailable")
    def test_native(self):
        for task in fixtures():
            r=run(task,"native")
            if task.name in ("affine","quadratic"):
                self.assertEqual(r["rmse"],0)
                self.assertTrue(r["native_metrics"]["complete"])
            elif task.name=="contradictory":
                self.assertEqual(r["status"],"CONTRADICTORY")
            elif task.name=="insufficient":
                self.assertEqual(r["status"],"MULTIPLE")
            else:
                self.assertEqual(r["status"],"OUTSIDE_GRAMMAR")
    def test_overlap(self):
        with self.assertRaises(ValueError):
            run(Task("bad",1,((0,1),(1,2)),((1,2),)),"qr")
