import numpy as np
import pytest
from scipy.integrate import solve_ivp
from umsd.raw_openbasis_discovery import Law,discover_openbasis,_pole_safe

T=np.linspace(0,3,151)

def traces(law):
    out=[]
    for y0 in (-1.6,1.5,.3,.85):
        s=solve_ivp(lambda t,u:law.rhs(u),(0,3),[y0],t_eval=T,method="DOP853",rtol=1e-10,atol=1e-12)
        assert s.success
        out.append(s.y[0])
    return out


@pytest.mark.parametrize("law",[
    Law("sin",1.5,(0.,0.,0.,0.,-.7)),
    Law("rational",0.,(0.,-.8,0.,0.),(0.,.35)),
    Law("polynomial",0.,(0.,-.35,0.,-.18)),
])
def test_exact_support_and_unknown_parameters(law):
    raw=traces(law)
    r=discover_openbasis(tuple(raw[:3]),raw[3],dt=.02)
    assert r.status=="ADMITTED"
    assert r.law.family==law.family and r.law.scale==law.scale
    assert np.array_equal(np.array(r.law.coefficients)!=0,np.array(law.coefficients)!=0)
    assert np.array_equal(np.array(r.law.denominator)!=0,np.array(law.denominator)!=0)
    assert np.allclose(r.law.coefficients,law.coefficients,atol=.006)
    assert np.allclose(r.law.denominator,law.denominator,atol=.006)


def test_validation_never_changes_generated_law():
    law=Law("tanh",1.5,(0.,0.,0.,0.,-.85));raw=traces(law)
    good=discover_openbasis(tuple(raw[:3]),raw[3],dt=.02)
    wrong=discover_openbasis(tuple(raw[:3]),raw[3][::-1],dt=.02)
    assert good.status=="ADMITTED" and wrong.status!="ADMITTED"
    assert good.law==wrong.law


def test_pole_and_excitation_refusals():
    law=Law("rational",0.,(0.,1.,0.,0.),(0.,-1.))
    assert not _pole_safe(law,-1.2,1.2)
    with pytest.raises(FloatingPointError): law.rhs(np.array([1.]))
    flat=np.ones(151)*.4
    assert discover_openbasis((flat,flat,flat),flat,dt=.02).status=="UNIDENTIFIABLE"
    with pytest.raises(ValueError): discover_openbasis((flat,flat,flat),flat,dt=-1.)
    with pytest.raises(ValueError): discover_openbasis((flat,flat),flat,dt=.02)
