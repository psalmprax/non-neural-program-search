import numpy as np
import pytest
from scipy.integrate import solve_ivp
from umsd.raw_openbasis_discovery import Law,discover_openbasis,_fit
from umsd.raw_equation_router import _batched_fits,discover_routed

T=np.linspace(0,3,151)

def traces(law):
    out=[]
    for y0 in (-1.6,1.5,.3,.85):
        s=solve_ivp(lambda t,u:law.rhs(u),(0,3),[y0],t_eval=T,method="DOP853",rtol=1e-10,atol=1e-12)
        assert s.success
        out.append(s.y[0])
    return out


def test_batched_fits_match_svd_and_reject_singular():
    rng=np.random.default_rng(20280117)
    x=rng.normal(size=(90,5)); y=.6*x[:,1]-.4*x[:,3]+rng.normal(size=90)*.01
    x[:,4]=x[:,1]
    supports=[(0,),(1,3),(0,2,3),(1,4)]
    fits=dict(_batched_fits(x,y,supports))
    assert (1,4) not in fits
    for ix in supports[:-1]:
        assert np.allclose(fits[ix],_fit(x,y,ix),rtol=1e-11,atol=1e-12)


@pytest.mark.parametrize("law,route",[
    (Law("polynomial",0.,(0.,-.35,0.,-.18)),"polynomial"),
    (Law("sin",1.5,(0.,0.,0.,0.,-.7)),"open"),
    (Law("rational",0.,(0.,-.8,0.,0.),(0.,.35)),"open"),
])
def test_route_and_validation_independent(law,route):
    raw=traces(law)
    good=discover_routed(tuple(raw[:3]),raw[3],dt=.02,mode="router")
    wrong=discover_routed(tuple(raw[:3]),raw[3][::-1],dt=.02,mode="router")
    assert good.route==wrong.route==route and good.law==wrong.law
    assert good.status=="ADMITTED" and wrong.status!="ADMITTED"
    assert good.law.family==law.family and good.law.scale==law.scale


def test_fast_open_replays_checked_coefficients():
    raw=traces(Law("sin",1.5,(0.,0.,0.,0.,-.7)))
    a=discover_openbasis(tuple(raw[:3]),raw[3],dt=.02)
    b=discover_routed(tuple(raw[:3]),raw[3],dt=.02,mode="fast_open")
    assert a.status==b.status=="ADMITTED"
    assert a.law==b.law


def test_bad_inputs_and_flat_refuse():
    a=np.full(151,.4)
    assert discover_routed((a,a,a),a,dt=.02).status=="UNIDENTIFIABLE"
    with pytest.raises(ValueError): discover_routed((a,a),a,dt=.02)
    with pytest.raises(ValueError): discover_routed((a,a,a),a,dt=-1.)
    with pytest.raises(ValueError): discover_routed((a,a,a),a,dt=.02,mode="bad")
