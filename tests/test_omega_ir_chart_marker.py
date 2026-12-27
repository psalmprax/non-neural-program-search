"""Conditional gauge representation, explicit universal-domain negative controls."""
import unittest
from scientia_x.omega_ir_chart_marker import (check_small,check_reserved,encode,decode,gauge,
    marker,dirty_chain,evaluate,reserved_bit_circuit)


class ChartMarkerTest(unittest.TestCase):
    def test_generic_even_extension(self):
        for k in ('zero','one','diagonal'):
            r=check_small(2,k)
            self.assertEqual(r['all_basis_states'],16)
            self.assertEqual(r['admitted'],12)
            self.assertEqual(r['scratch'],0)

    def test_reserved_all_basis_small(self):
        for m in (2,3,4,5):
            r=check_reserved(m)
            self.assertEqual(r['all_basis_states'],1<<(2*m))
            self.assertEqual(r['admitted'],((1<<m)-1)*((1<<(m-1))+1))
            self.assertGreater(r['outside_contract_counterexamples'],0)

    def test_marker_collision_negative(self):
        for m in (2,3,4):
            for a in range(1,1<<m):
                self.assertEqual(gauge(a,0)[:2],gauge(0,a)[:2]);self.assertNotEqual(gauge(a,0)[2],gauge(0,a)[2])
                for kind in ('zero','one','diagonal'):
                    with self.assertRaises(ValueError):encode(a,marker(a,kind),kind)
                    self.assertEqual(decode(*encode(0,a,kind),kind),(0,a))

    def test_actual24_outside_invariant(self):
        g=reserved_bit_circuit(12);x,y=1,2048;out=evaluate(24,g,x|(y<<12))
        self.assertEqual((out&4095,out>>12),(2048,2049));self.assertNotEqual(out&4095,gauge(x,y)[0])
        self.assertEqual(sum(op=='CCX' for op,*_ in g),51)
        self.assertEqual(evaluate(24,g[::-1],out),x|(y<<12))

    def test_dirty_chain_no_clean_ancilla(self):
        for k in (3,4,5):
            n=2*k-1;target=k;dirty=tuple(range(k+1,n));g=dirty_chain(n,tuple(range(k)),target,dirty)
            self.assertEqual(len(g),4*k-8)
            for x in range(1<<n):
                self.assertEqual(evaluate(n,g,x),x^((1<<target) if x&((1<<k)-1)==(1<<k)-1 else 0))
