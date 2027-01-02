import numpy as np
import pytest
from umsd.raw_weak_discovery import _weights, discover_raw, raw_features


@pytest.mark.parametrize("half",[8,12])
@pytest.mark.parametrize("step",[.02,.13])
def test_corrected_weights_obey_discrete_integration_by_parts(half,step):
    x=np.linspace(-1,1,2*half+1)*half*step
    w,d,dd=_weights(step,half,True)
    for k in range(5):
        assert np.isclose(d @ x**k, (-k*w @ x**(k-1)) if k else 0, atol=1e-10)
        assert np.isclose(dd @ x**k, (k*(k-1)*w @ x**(k-2)) if k>1 else 0, atol=1e-9)
    assert d[0]==d[-1]==dd[0]==dd[-1]==0


@pytest.mark.parametrize("method",["strong","weak","weak_corrected"])
def test_shape_matched_scalar_and_periodic(method):
    a=np.linspace(0,1,81)
    x,y=raw_features(a,.02,None,method)
    assert x.shape==(17,4) and y.shape==(17,)
    a=np.tile(a[:,None],(1,48))
    x,y=raw_features(a,.02,.1,method)
    assert x.shape==(204,6) and y.shape==(204,)
    assert np.allclose(x[:,0],1)
    if method!="weak":
        assert np.max(np.abs(x[:,4:]))<1e-10


def test_constant_periodic_field_has_zero_weak_derivatives():
    a=np.ones((81,48))*0.7
    x,y=raw_features(a,.02,.1,"weak_corrected")
    assert np.max(np.abs(x[:,4:]))<1e-10
    assert np.max(np.abs(y))<1e-10


@pytest.mark.parametrize("method",["strong","weak","weak_corrected"])
def test_flat_nonidentifiable(method):
    data=np.ones(151)
    r=discover_raw((data,data,data),data,dt=.02,method=method)
    assert r.status=="UNIDENTIFIABLE"


def test_invalid_observations_and_grid_refused():
    with pytest.raises(ValueError): raw_features(np.array([1.,np.nan]), .02,None,"weak")
    with pytest.raises(ValueError): raw_features(np.ones(151), -1,None,"weak")
    with pytest.raises(ValueError): raw_features(np.ones((151,48)), .02,None,"weak")
    with pytest.raises(ValueError): discover_raw((np.ones(151),),np.ones(151),dt=.02)


def test_validation_never_changes_threshold_or_coefficients():
    t=np.linspace(0,3,151)
    train=tuple(u*np.exp(-.65*t) for u in (.2,.6,1.4))
    valid=.8*np.exp(-.65*t)
    a=discover_raw(train,valid,dt=.02,method="weak_corrected")
    b=discover_raw(train,valid[::-1],dt=.02,method="weak_corrected")
    assert a.status=="ADMITTED" and b.status=="VALIDATION_FAILED"
    assert a.threshold==b.threshold and a.coefficients==b.coefficients
    assert np.isclose(a.coefficients[1],-.65,rtol=.02)


def test_strict_gate_preserves_coefficients_and_refuses_bad_holdout():
    from umsd.raw_weak_discovery import _strict_gate
    t=np.linspace(0,3,151)
    train=tuple(u*np.exp(-.65*t) for u in (.2,.6,1.4))
    valid=.8*np.exp(-.65*t)
    a=discover_raw(train,valid,dt=.02,method="weak_corrected")
    b=discover_raw(train,valid,dt=.02,method="weak_gated")
    assert a.status==b.status=="ADMITTED"
    assert a.threshold==b.threshold and a.coefficients==b.coefficients
    assert not _strict_gate(np.array(a.coefficients),valid[::-1],.02,None)
    assert not _strict_gate(np.array(a.coefficients),valid[:20],.02,None)
