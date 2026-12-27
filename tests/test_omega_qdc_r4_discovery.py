import numpy as np
from scientia_x.omega_qdc_symbolic import factors
from scientia_x.omega_qdc_precision import commutator_targets,unitary
from scientia_x.omega_qdc_orientation import orientation_candidates

def test_factor_and_commutator():
    p=[[15,23,39,71]]*2
    assert 7 in factors(p,[],limit=2)
    U=unitary(np.cos(.02),np.array([0,0,np.sin(.02)]));v,w=commutator_targets(U)
    assert np.linalg.norm(v@w@v.conj().T@w.conj().T-U)<1e-8
    assert len(list(orientation_candidates(5,[3],1,32,budget=16)))>1
