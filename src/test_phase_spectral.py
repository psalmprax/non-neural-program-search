import unittest
import numpy as np
from scientia_x.phase_spectral import sparse_walsh,invert
class PhaseSpectralTests(unittest.TestCase):
    def test_sparse_domain(self):
        x=1/np.sqrt(256+np.arange(256));tol=x*2**-12
        m,c,_=sparse_walsh(x,tol)
        self.assertLessEqual(np.max(abs(invert(m,c,256)-x)/tol),1.)
        self.assertLess(len(m),len(x))
