from unittest import TestCase
from scientia_x.causal_compiler import root, improve, synthesize


class CompilerTests(TestCase):
    def test_synthesis(self):
        self.assertEqual(synthesize()["products"],3)
        self.assertEqual(synthesize(((1,1,1,1),(0,0,0,0)))["products"],1)
        self.assertEqual(synthesize(((1,0,0,0),(0,0,0,1)))["products"],2)
        with self.assertRaises(ValueError):
            synthesize(((1,2),))

    def test_recursive_prefixes(self):
        batch=[[1,2,3],[1,2,4],[1,2,3]]
        g=root(batch)
        self.assertEqual(len(g["nodes"]),9)
        g=improve(g)
        self.assertEqual(len(g["nodes"]),4)
        g=improve(g)
        self.assertEqual(len(g["final_queries"]),2)
        g=improve(g)
        self.assertEqual(g["rotation"]["products"],3)
        with self.assertRaises(ValueError):
            improve(g)
        with self.assertRaises(ValueError):
            root([[1],[1,2]])
