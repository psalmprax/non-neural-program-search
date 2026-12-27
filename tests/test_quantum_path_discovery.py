import random
import unittest
from scientia_x.quantum_path_discovery import compile_circuit,ResourceLimit,rmul,zeta
try:
    from apedp_dyn.vqc_exact_oracle import DenseExact, cyclo_sqrt_den_to_exact
except ImportError:
    DenseExact=None

class PathDiscoveryTests(unittest.TestCase):
    def test_ring_and_support(self):
        self.assertEqual(rmul(zeta(3),zeta(5)),(1,0,0,0))
        c=compile_circuit(4,[('H',0),('CX',0,1),('CX',1,2),('CX',2,3)])
        self.assertEqual(c.amplitude(0).numerator,(1,0,0,0))
        self.assertEqual(c.amplitude(15).numerator,(1,0,0,0))
        self.assertTrue(c.amplitude(2).stats['support_rejected'])
        p=c.marginal({0:0,3:1});self.assertEqual(p.numerator,(0,0,0,0))
        self.assertEqual(c.marginal({}).complex_value(),1)
        self.assertAlmostEqual(c.pauli([(0,'X'),(1,'X'),(2,'X'),(3,'X')]).complex_value(),1)
        self.assertEqual(compile_circuit(4,[],initial_basis=5).amplitude(5).numerator,(1,0,0,0))

    def test_gauss_and_nonclifford(self):
        q=compile_circuit(3,[('H',0),('S',0),('H',0)])
        self.assertEqual(q.amplitude(0,branch_budget=0).stats['gauss_eliminations'],1)
        self.assertAlmostEqual(q.amplitude(0).complex_value(),.5+.5j)
        q=compile_circuit(3,[('H',0),('T',0),('H',0)])
        with self.assertRaisesRegex(ResourceLimit,'branch'):q.amplitude(0,branch_budget=0)
        self.assertAlmostEqual(q.amplitude(0,branch_budget=1).complex_value(),.8535533905932737+.35355339059327373j)

    def test_large_factorization(self):
        n=128
        c=compile_circuit(n,[g for i in range(n) for g in [('H',i),('T',i),('H',i)]])
        a=c.amplitude(0,branch_budget=n)
        self.assertEqual(a.stats['branches'],n)
        self.assertEqual(a.stats['component_splits'],n-1)
        m=c.marginal({i:0 for i in range(8)},branch_budget=20)
        self.assertEqual(m.stats['branches'],16)
        p=((2+2**.5)/4)**8
        self.assertAlmostEqual(m.complex_value(),p)

    def test_explicit_safe_resource_caps(self):
        with self.assertRaisesRegex(ResourceLimit,'path'):compile_circuit(2,[('H',0),('H',1)],max_paths=1)
        with self.assertRaisesRegex(ResourceLimit,'phase term'):compile_circuit(2,[('H',0),('H',1),('T',0),('T',1)],term_budget=1)
        n=16;g=[('H',i) for i in range(n)]+[('CZ',i,i+1) for i in range(n-1)]+[('H',i) for i in range(n)]
        self.assertEqual(compile_circuit(n,g).amplitude(0,recursion_limit=1).complex_value(),2**(-n//2))
        nonlinear=[g for j in range(3) for g in [('H',j),('T',j),('H',j)]]
        with self.assertRaisesRegex(ResourceLimit,'recursion'):compile_circuit(3,nonlinear).amplitude(0,recursion_limit=1)
        self.assertEqual(compile_circuit(n,g).amplitude(0,branch_budget=0).complex_value(),2**(-n//2))
        with self.assertRaises(ValueError):compile_circuit(2,[('CX',0,0)])
        with self.assertRaises(ValueError):compile_circuit(2,[('RX',0)])
        with self.assertRaises(ValueError):compile_circuit(2,[]).pauli([(0,'X'),(0,'Y')])

    @unittest.skipIf(DenseExact is None,'APEDP independent oracle companion not installed')
    def test_independent_exact_ring_mixed_family(self):
        r=random.Random(40021)
        for n in range(1,6):
            for _ in range(6):
                g=[]
                for _ in range(20):
                    op=r.choice(['H','X','Y','S','T','TDG','SDG','Z','P8']+(['CNOT','CZ','SWAP'] if n>1 else [])+(['CCX','CCZ'] if n>2 else []))
                    k=3 if op in ('CCX','CCZ') else 2 if op in ('CNOT','CZ','SWAP') else 1
                    g.append((op,*r.sample(range(n),k),*([r.randrange(8)] if op=='P8' else [])))
                q=compile_circuit(n,g);o=DenseExact(n).run(g)
                for x in range(1<<n):
                    a=q.amplitude(x);self.assertEqual(cyclo_sqrt_den_to_exact(a.numerator,a.hadamards),o.amplitude(x))
                for _ in range(3):
                    w=sorted(r.sample(range(n),r.randrange(n+1)));label=r.randrange(1<<len(w))
                    a=q.marginal({i:(label>>k)&1 for k,i in enumerate(w)})
                    self.assertEqual(cyclo_sqrt_den_to_exact(a.numerator,a.hadamards),o.marginal(w)[label])
                    p=[(i,r.choice(('X','Y','Z','I'))) for i in r.sample(range(n),r.randrange(n+1))]
                    a=q.pauli(p);self.assertEqual(cyclo_sqrt_den_to_exact(a.numerator,a.hadamards),o.pauli(p))
if __name__=='__main__':unittest.main()
