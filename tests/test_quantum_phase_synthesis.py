"""Independent R4 ring verification for source-table circuit synthesis."""
import random,unittest
from scientia_x.quantum_phase_synthesis import synthesize_phase_table,SynthesisLimit
from scientia_x.quantum_path_discovery import compile_circuit,rmul,zeta

class PhaseSynthesisTests(unittest.TestCase):
    def test_exact_r4_superposition(self):
        r=random.Random(8228)
        for n in range(1,7):
            for _ in range(3):
                terms=[(r.randrange(1,1<<n),r.randrange(1,8)) for _ in range(n+3)]
                offset=r.randrange(8)
                table=[(offset+sum(c*((x&m).bit_count()%2) for m,c in terms))%8 for x in range(1<<n)]
                d=synthesize_phase_table(n,table,candidate_budget=250,max_depth=3)
                for key,offset_key in [('gates','global_phase'),('baseline_gates','baseline_global_phase')]:
                    q=compile_circuit(n,[('H',j) for j in range(n)]+list(d[key]))
                    for x,phase in enumerate(table):
                        a=q.amplitude(x)
                        self.assertEqual(a.hadamards,n)
                        self.assertEqual(rmul(a.numerator,zeta(d[offset_key])),zeta(phase))
                self.assertLessEqual(d['cost']['gates'],d['baseline_cost']['gates'])
    def test_discovered_chart(self):
        # A multiwire parity appears only in source table. No generating
        # chart or gate list is supplied to the synthesizer.
        n=5;table=[(3+((x&31).bit_count()%2))%8 for x in range(1<<n)]
        q=synthesize_phase_table(n,table,candidate_budget=500)
        self.assertLess(q['cost']['gates'],q['baseline_cost']['gates'])
        self.assertEqual(q['global_phase'],3)
        self.assertEqual(q['certificate']['checked_basis_states'],32)
    def test_direct_control_and_zero_search(self):
        q=synthesize_phase_table(4,[(2+4*((x&7)==7))%8 for x in range(16)],candidate_budget=0)
        self.assertEqual(q['cost']['gates'],1)
        self.assertEqual(q['method'],'direct')
        self.assertEqual(q['candidates_explored'],0)
        q=synthesize_phase_table(3,[7]*8,candidate_budget=0)
        self.assertEqual(q['gates'],())
        self.assertEqual(q['global_phase'],7)
    def test_reject_outside_domain(self):
        for m,c in [(3,1),(7,2),(15,4)]:
            with self.assertRaises(SynthesisLimit):
                synthesize_phase_table(4,[c if x&m==m else 0 for x in range(16)])
        for kw in [{'candidate_budget':20001},{'beam_width':0},{'max_depth':9}]:
            with self.assertRaises(SynthesisLimit):synthesize_phase_table(2,[0]*4,**kw)
    def test_reversible_basis_restore(self):
        # Dense parity route with overlapping, nonstandard masks.
        masks=[3,6,9,10,17,19,25,29]
        q=synthesize_phase_table(5,[sum((j+1)*((x&m).bit_count()%2) for j,m in enumerate(masks))%8 for x in range(32)],candidate_budget=0)
        self.assertEqual(q['certificate']['checked_basis_states'],32)
        self.assertTrue(q['candidate_certificates']['shared-parity']['global_phase_preserved'])

if __name__=='__main__':unittest.main()
