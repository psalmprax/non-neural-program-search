import unittest
import json
from pathlib import Path
from scientia_x.omega_ir_carry_affine import affine_basis,validate_certificate,rank_hypotheses
from scientia_x.omega_ir_carry_reachability import legal_syndromes,ksq,ksqrt,kinv,kmul,carry_reference,DomainFailure

class CarryAffineTests(unittest.TestCase):
    def test_exact_affine_full_basis(self):
        points=[(0,7)]+[(i+1,7^(1<<i)) for i in range(12)]
        c=affine_basis(points,12)
        self.assertEqual(c['rank'],12)
        self.assertTrue(validate_certificate(points,c))
        mutated=dict(c,rank=11)
        with self.assertRaises(ValueError):validate_certificate(points,mutated)

    def test_deficient_panel_has_constant_parities(self):
        rows=[(1,1<<i,0) for i in range(11)]+[(1,0,0)]
        result=rank_hypotheses(rows,[[]]*len(rows))
        self.assertEqual(result['high_affine']['rank'],11)
        self.assertEqual(result['surviving_constant_high_parities'],[(2048,0)])
        self.assertFalse(result['high_fixed_nonzero_affine_bit_rejected'])

    def test_full_high_panel_rejects_all_basis_bits(self):
        rows=[(1,1<<i,0) for i in range(12)]+[(1,0,0)]
        result=rank_hypotheses(rows,[[]]*len(rows))
        self.assertTrue(result['high_fixed_nonzero_affine_bit_rejected'])
        self.assertFalse(result['joint_fixed_nonzero_affine_bit_rejected'])
        self.assertEqual(result['surviving_constant_high_parities'],[])
        with self.assertRaises(ValueError):rank_hypotheses([(1,0,1)],[[]])

    def test_field_and_legal_input_validation(self):
        for v in (1,2048,4095,0x542345,0xffffff):
            self.assertEqual(kmul(v,kinv(v)),1)
            self.assertEqual(ksqrt(ksq(v)),v)
        self.assertEqual(legal_syndromes([(0,3)]),(3,)*70)
        for errors in ([(0,0)],[(4095,1)],[(0,1),(0,2)]):
            with self.assertRaises(ValueError):legal_syndromes(errors)

    def test_frozen_actual_high_weight_certificate(self):
        path=Path(__file__).resolve().parents[1]/'results/axiom-ir-r1/public-carry-affine-high-r2-receipt.json'
        r=json.loads(path.read_text())
        self.assertEqual(len(r['panel_cases']),64)
        self.assertTrue(all(34<=len(x)<=35 for x in r['panel_cases']))
        self.assertEqual(r['full_decoder_control']['value_errors'],[])
        self.assertEqual(r['full_decoder_control']['phase_errors'],[])
        got=rank_hypotheses(r['actual_carry_rows'],r['panel_cases'],34)
        cert=r['affine_falsifiers'][-1]
        self.assertEqual(json.dumps(got,sort_keys=True),json.dumps(cert,sort_keys=True))
        self.assertEqual(got['carry_affine']['rank'],24)
        self.assertEqual(len(got['outside_msb_rows']),40)
        # Serialized certificate validation must reject a mutated independent row.
        indexed=[(i,x|(y<<12)) for i,(x,y,f) in enumerate(r['actual_carry_rows'])]
        self.assertTrue(validate_certificate(indexed,cert['carry_affine']))
        mutated=dict(cert['carry_affine'],independent_indices=cert['carry_affine']['independent_indices'][:-1])
        with self.assertRaises(ValueError):validate_certificate(indexed,mutated)

    def test_word_reference_negative_on_zero(self):
        with self.assertRaises(DomainFailure):carry_reference(legal_syndromes([]))

if __name__=="__main__":unittest.main()
