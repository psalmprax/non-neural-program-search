import unittest
from scientia_x.omega_affine_discovery import conjecture,distance_table,shortest_path
class DiscoveryTests(unittest.TestCase):
    def test_inference(self):
        c=conjecture(2,lambda x:(x^1,(x>>1)&1));self.assertEqual(c['rows'],(1,2));self.assertEqual(c['offset'],1);self.assertEqual(c['phase_mask'],2);self.assertEqual(c['status'],'CONJECTURE')
    def test_path_and_read_only_cache(self):
        d,_=distance_table(3);self.assertEqual(len(d),168)
        for r,v in d.items():self.assertEqual(len(shortest_path(r)),v)
        with self.assertRaises(TypeError):d[(1,2,4)]=3
    def test_bounds_and_singular(self):
        with self.assertRaises(ValueError):distance_table(5)
        with self.assertRaises(ValueError):shortest_path((1,1))
