"""Independent polynomial reference checks; optional cross-repo circuit test in study."""
import unittest
from scientia_x.omega_ir_field_search import candidates, invert_matrix, gf8_terms, gf4_candidates


def reference(a,b,p):
    z=0
    for i in range(b.bit_length()):
        if b>>i&1:z ^= a<<i
    while z.bit_length() >= p.bit_length():
        z ^= p<<(z.bit_length()-p.bit_length())
    return z


def check_terms(terms,n,p):
    for i in range(n):
        for j in range(n):
            value=0
            for a,b,c in terms:
                if a>>i&1 and b>>j&1:value ^= c
            if value!=reference(1<<i,1<<j,p):return False
    return True


class FieldSearchTest(unittest.TestCase):
    def test_subfield_terms(self):
        assert len(gf8_terms())==6
        assert check_terms(gf8_terms(),3,11)


    def test_all_projective_subsets_first_generator(self):
        cs=list(candidates(1))
        assert len(cs)==108
        assert any(8 in c['points'] for c in cs)
        assert any(8 not in c['points'] for c in cs)
        assert all(len(c['terms'])==42 and check_terms(c['terms'],12,4179) for c in cs)


    def test_reject_bad_tensor_and_singular_interpolation(self):
        t=list(next(candidates(1))['terms']);a,b,c=t[0];t[0]=(a,b,c^1)
        assert not check_terms(t,12,4179)
        with self.assertRaises(ValueError):invert_matrix([[1,1],[1,1]])
        with self.assertRaises(ValueError):list(candidates(0))

    def test_gf4_crt_all_quadratic_subsets(self):
        cs=list(gf4_candidates(1));assert len(cs)==40
        assert all(len(c['terms'])==42 and check_terms(c['terms'],12,4179) for c in cs)
        with self.assertRaises(ValueError):list(gf4_candidates(0))
