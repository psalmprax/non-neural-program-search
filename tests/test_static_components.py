import random
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from static_components import components


def reference(vertices, edges):
    forward = {v: set() for v in vertices}
    for a, b in edges:
        if a in forward and b in forward:
            forward[a].add(b)

    def reachable(v):
        seen, stack = set(), [v]
        while stack:
            x = stack.pop()
            if x not in seen:
                seen.add(x)
                stack.extend(forward[x] - seen)
        return seen

    reach = {v: reachable(v) for v in vertices}
    return sorted({tuple(sorted(w for w in reach[v] if v in reach[w]))
                   for v in vertices if any(w != v and v in reach[w] for w in reach[v])})


class ComponentTests(unittest.TestCase):
    def test_seeded_reference_parity(self):
        rng = random.Random(17048)
        for _ in range(250):
            v = list(range(rng.randint(1,30)))
            e = [(a,b) for a in v for b in v if rng.random()<0.12]
            expected = [list(g) for g in reference(v,e)]
            self.assertEqual(components(v,e),expected)
            self.assertEqual(components(reversed(v),reversed(e)),expected)

    def test_large_acyclic_and_cyclic_graphs(self):
        v = list(range(20000))
        e = list(zip(v,v[1:]))
        self.assertEqual(components(v,e),[])
        self.assertEqual(components(v,e+[(v[-1],v[0])]),[v])

    def test_boundary_and_self_edges(self):
        self.assertEqual(components([1,2],[(1,1),(1,3),(3,2),(2,1)]),[])
        self.assertEqual(components([1,2],[(1,2),(2,1),(1,2)]),[[1,2]])

if __name__=='__main__': unittest.main()
