"""Fresh exact coefficient tests for the optimized quadratic/tensor solver."""
import itertools,random,unittest
from scientia_x.quantum_path_discovery import (
    compile_circuit,_quadratic_sum,_Context,zeta,radd,ZERO,ResourceLimit)

class R4Tests(unittest.TestCase):
    def test_quadratic_raw_ring(self):
        r=random.Random(921771)
        for n in range(1,13):
            for _ in range(24):
                # independently enumerate the defining Boolean phase polynomial
                p={1<<j:2*r.randrange(4) for j in range(n)}
                for j,k in itertools.combinations(range(n),2):
                    if r.random()<.3:p[(1<<j)|(1<<k)]=4
                p={m:v for m,v in p.items() if v}
                want=ZERO
                for x in range(1<<n):
                    want=radd(want,zeta(sum(c for m,c in p.items() if x&m==m)))
                ctx=_Context(0,200000,1)
                self.assertEqual(_quadratic_sum(p,(1<<n)-1,ctx),want)
                self.assertEqual(ctx.quadratic_fast_calls,1)
    def test_tensor_trace_and_caps(self):
        g=[q for j in range(128) for q in [('H',j),('T',j),('H',j)]]
        c=compile_circuit(128,g)
        q=c.marginal({7:0},branch_budget=2)
        self.assertEqual(q.stats['queried_factors'],1)
        self.assertEqual(q.stats['omitted_hadamards'],254)
        self.assertAlmostEqual(q.complex_value(),(2+2**.5)/4)
        self.assertEqual(c.marginal({},branch_budget=0).numerator,(1<<256,0,0,0))
        self.assertEqual(c.pauli([],branch_budget=0).numerator,(1<<256,0,0,0))
        with self.assertRaises(ResourceLimit):c.marginal({7:0,8:0},branch_budget=1)
    def test_disconnected_global_phase(self):
        # Y contributes global i and initial basis offsets. Observables must
        # cancel this scalar, but amplitude retains it.
        c=compile_circuit(3,[('Y',0),('H',1),('P8',1,7)],initial_basis=4)
        self.assertEqual(c.amplitude(5).numerator,(0,0,1,0))
        self.assertAlmostEqual(c.marginal({0:1,2:1},branch_budget=0).complex_value(),1)
        self.assertAlmostEqual(c.pauli([(0,'Z'),(2,'Z')],branch_budget=0).complex_value(),1)
    def test_factor_local_sampling(self):
        try:
            from apedp_dyn.vqc_exact_oracle import DenseExact
            from scripts.quantum_path_sampling_benchmark import independent_samples
        except ImportError:self.skipTest('APEDP/GTC companions unavailable')
        g=[('H',0),('CX',0,3),('T',3),('H',3),('Y',1),('H',1),('P8',1,5),('H',4),('CX',4,2),('H',2)]
        w=(3,1,2,0,4);basis=21
        q=compile_circuit(5,g,initial_basis=basis)
        # Oracle initial basis via explicit X operations before source.
        o=DenseExact(5).run([('X',i) for i in range(5) if basis>>i&1]+g)
        expected=independent_samples(dict(enumerate(o.marginal(w))),len(w),128,925)
        actual=q.sample(128,w,seed=925)
        self.assertEqual(actual['labels'],expected)
        self.assertEqual(actual['stats']['sampling_factors'],3)
        self.assertLessEqual(actual['stats']['marginal_queries'],7)
        with self.assertRaises(ResourceLimit):q.sample(128,w,seed=925,query_limit=1)
        p=compile_circuit(128,[a for j in range(128) for a in [('H',j),('T',j),('H',j)]])
        a=p.sample(32,seed=271)
        self.assertEqual(a['stats']['marginal_queries'],128)
        self.assertEqual(a['stats']['prefix_cache_hits'],31*128)
if __name__=='__main__':unittest.main()
