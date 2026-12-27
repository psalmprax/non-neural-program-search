import unittest
import json
from pathlib import Path
from scientia_x.omega_ir_carry_polynomial import quadratic_certificate,compact_polynomial_certificate,monomial_masks,lifted

class PolynomialMarkerTest(unittest.TestCase):
    def test_degree_two_complete_cube(self):
        for w in (2,3,4,5):
            r=quadratic_certificate(enumerate(range(1<<w)),w)
            self.assertTrue(r['all_nonconstant_quadratic_invariants_rejected'])
            self.assertEqual(r['affine_feature_certificate']['rank'],w*(w+1)//2)
    def test_linearly_full_but_quadratic_deficient(self):
        # Excluding 11 leaves rank2 in original bits but x*y remains fixed 0.
        r=quadratic_certificate(enumerate([0,1,2]),2)
        self.assertFalse(r['all_nonconstant_quadratic_invariants_rejected'])
        self.assertEqual(r['surviving_quadratic_basis'],[{'monomial_masks':[3],'constant':0}])
    def test_actual_lifted_high_panel(self):
        base=Path(__file__).resolve().parents[1]/'results/axiom-ir-r1'
        files=['public-carry-affine-r2-receipt.json','public-carry-affine-high-r2-receipt.json']
        rows=[]
        for fname in files:
            r=json.loads((base/fname).read_text())
            rows.extend((len(e),x,y) for e,(x,y,f) in zip(r['panel_cases'],r['actual_carry_rows']) if x and not f)
        all17=quadratic_certificate([(i,y) for i,(w,x,y) in enumerate(rows) if w>=17],12)
        high34=quadratic_certificate([(i,y) for i,(w,x,y) in enumerate(rows) if w>=34],12)
        self.assertEqual(all17['affine_feature_certificate']['rank'],78)
        self.assertEqual(high34['affine_feature_certificate']['rank'],76)
        self.assertEqual(len(high34['surviving_quadratic_basis']),2)
    def test_cubic_complete_and_deficient(self):
        full=compact_polynomial_certificate(enumerate(range(8)),3,3)
        self.assertEqual(full['affine_feature_certificate']['rank'],7)
        self.assertEqual(full['nullspace_dimension'],0)
        deficient=compact_polynomial_certificate(enumerate(range(7)),3,3)
        self.assertEqual(deficient['affine_feature_certificate']['rank'],6)
        self.assertEqual(deficient['nullspace_dimension'],1)
        self.assertEqual(deficient['nullspace_basis_hex'],[{'coefficients_hex':'40','sample_constant':0}])
    def test_actual_512_cubic_receipt(self):
        p=Path(__file__).resolve().parents[1]/'results/axiom-ir-r1/public-carry-cubic-r2.1-receipt.json'
        r=json.loads(p.read_text());self.assertEqual(len(r['actual_rows']),512)
        rows=[(i,x,y) for i,(x,y,f) in enumerate(r['actual_rows']) if x and not f]
        self.assertEqual(len(rows),511)
        self.assertEqual((r['rare_chart_one_nonzero_high'][0]['x'],r['rare_chart_one_nonzero_high'][0]['y']),(0,164))
        low=compact_polynomial_certificate([(i,x) for i,x,y in rows],12,3)
        self.assertEqual(low['affine_feature_certificate']['rank'],298)
        for width,vals,d,rank,null in ((12,[(i,y) for i,x,y in rows],3,298,0),(24,[(i,x|(y<<12)) for i,x,y in rows],3,510,1814)):
            actual=compact_polynomial_certificate(vals,width,d);actual['coordinate_group']='high' if width==12 else 'joint'
            cert=next(x for x in r['feature_profiles'] if x['coordinate_group']==actual['coordinate_group'] and x['maximum_degree']==d)
            self.assertEqual(json.dumps(actual,sort_keys=True),json.dumps(cert,sort_keys=True))
            self.assertEqual(actual['affine_feature_certificate']['rank'],rank)
            self.assertEqual(actual['nullspace_dimension'],null)
            if null:
                # A changed coefficient cannot pass even the complete
                # ordinary sample when XORed with an excluded linear bit.
                masks=monomial_masks(width,d);orig=int(actual['nullspace_basis_hex'][0]['coefficients_hex'],16)
                values={((orig^1)&lifted(v,masks)).bit_count()%2 for i,v in vals}
                self.assertEqual(values,{0,1})
    def test_nonzero_invariant(self):
        r=quadratic_certificate(enumerate([0,3]),2)
        self.assertEqual(len(r['surviving_quadratic_basis']),2)
        for q in r['surviving_quadratic_basis']:
            for x in (0,3):
                self.assertEqual(sum(int(x&m==m) for m in q['monomial_masks'])%2,q['constant'])

if __name__=="__main__":unittest.main()
