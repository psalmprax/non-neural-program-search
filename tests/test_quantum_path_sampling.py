import unittest,random
from scientia_x.quantum_path_discovery import compile_circuit,exact_bernoulli,ResourceLimit,real_sign
try:
    from apedp_dyn.vqc_exact_oracle import DenseExact
    from scripts.quantum_path_sampling_benchmark import independent_samples
except ImportError:
    DenseExact=None

class ExactPathSamplingTests(unittest.TestCase):
    def test_exact_ratio_and_resource(self):
        self.assertEqual(real_sign(-1,1),1)
        self.assertEqual(real_sign(1,-1),-1)
        self.assertEqual(exact_bernoulli((1,0,0,0),(2,0,0,0),iter([0]).__next__),(1,1))
        self.assertEqual(exact_bernoulli((1,0,0,0),(2,0,0,0),iter([1]).__next__),(0,1))
        self.assertEqual(exact_bernoulli((0,0,0,0),(2,0,0,0),iter([]).__next__),(0,0))
        self.assertEqual(exact_bernoulli((2,0,0,0),(2,0,0,0),iter([]).__next__),(1,0))
        with self.assertRaisesRegex(ResourceLimit,'random-bit'):exact_bernoulli((1,0,0,0),(3,0,0,0),iter([0,1,0,1]).__next__,4)
    def test_ghz_support_and_cached_prefix(self):
        c=compile_circuit(64,[('H',0)]+[('CX',0,i) for i in range(1,64)])
        q=c.sample(32,seed=91)
        self.assertEqual(set(q['labels']),{0,(1<<64)-1})
        self.assertEqual(q['stats']['marginal_queries'],127)
        self.assertEqual(q['stats']['prefix_cache_hits'],32*64-127)
        self.assertEqual(q['stats']['random_bits'],32)
        self.assertEqual(q,c.sample(32,seed=91))
        with self.assertRaisesRegex(ResourceLimit,'sampling marginal query'):c.sample(2,query_limit=1)
    def test_selected_wire_order(self):
        c=compile_circuit(5,[],initial_basis=(1<<3)|(1<<1))
        self.assertEqual(c.sample(4,[3,0,1],seed=0)['labels'],[5]*4)
        self.assertEqual(c.sample(2,[],query_limit=0)['labels'],[0,0])
        with self.assertRaises(ValueError):c.sample(1,[1,1])
    @unittest.skipIf(DenseExact is None,'APEDP/GTC companions not available')
    def test_independent_conditional_labels(self):
        g=[('H',0),('H',1),('T',0),('CCZ',0,1,2),('CX',0,2),('H',0),('Y',2)]
        q=compile_circuit(3,g);o=DenseExact(3).run(g);w=(2,0)
        expected=independent_samples(dict(enumerate(o.marginal(w))),2,128,919)
        self.assertEqual(q.sample(128,w,seed=919)['labels'],expected)

if __name__=='__main__':unittest.main()
