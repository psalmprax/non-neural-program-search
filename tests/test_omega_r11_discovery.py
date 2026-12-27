import numpy as np
import pytest
from scientia_x.omega_r11_discovery import binary_chain,chain_search,fit_candidates,predict
def test_chain_budget_and_valid_path():
    for policy in ('star','general','adaptive'):
        r=chain_search(123,256,seed=1,policy=policy)
        assert r['pair_proposals']==sum(r['arm_proposals'].values())==256
        v=[1]
        for a,b in r['steps']:v.append(v[a]+v[b])
        assert v[-1]==123 and len(r['steps'])<=len(binary_chain(123))
    with pytest.raises(ValueError):chain_search(0,20,seed=1)
    with pytest.raises(ValueError):chain_search(2,20,seed=1,block=64)
def test_rational_fit_missing_rows():
    x=np.arange(1.,11.);y=5*x/(2+x);y[1]=np.nan
    fits=fit_candidates(x,y);saturation=next(a for a in fits if a['family']=='saturation')
    np.testing.assert_allclose(predict(x,saturation),5*x/(2+x),rtol=1e-4)
    assert saturation['observations']==9
    with pytest.raises(ValueError):predict([-1],saturation)

def test_cpu_deadline_still_returns_a_valid_baseline():
    from scientia_x.omega_r11_discovery import chain_search,binary_chain
    r=chain_search(37,100000,seed=12,cpu_budget_ns=1)
    assert r['pair_proposals']<=1 and r['steps']==binary_chain(37)
    assert chain_search(37,64,seed=12)['pair_proposals']==64
