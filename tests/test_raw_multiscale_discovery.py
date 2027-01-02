import numpy as np
import pytest
from umsd.raw_multiscale_discovery import discover_multiscale,multiscale_features

@pytest.mark.parametrize("mode",["local","spectral"])
def test_periodic_constant_has_zero_derivative_moments(mode):
    a=np.full((151,48),.7)
    x,y=multiscale_features(a,.02,.1,mode)
    assert x.shape==(312,6)
    assert len(y)==312
    assert np.max(np.abs(x[:,4:]))<1e-10
    assert np.max(np.abs(y))<1e-10
    assert np.allclose(x[:,1],.7*x[:,0])


@pytest.mark.parametrize("mode",["local","spectral"])
def test_scalar_exponential_and_validation_independence(mode):
    t=np.linspace(0,3,151)
    tr=tuple(u*np.exp(-.65*t) for u in (.2,.6,1.4))
    valid=.8*np.exp(-.65*t)
    a=discover_multiscale(tr,valid,dt=.02,mode=mode)
    b=discover_multiscale(tr,valid[::-1],dt=.02,mode=mode)
    assert a.status=="ADMITTED" and b.status!="ADMITTED"
    assert a.coefficients==b.coefficients
    assert np.array_equal(np.array(a.coefficients)!=0,[False,True,False,False])
    assert np.isclose(a.coefficients[1],-.65,rtol=.015)


@pytest.mark.parametrize("mode",["local","spectral"])
def test_flat_refused(mode):
    data=np.ones(151)
    assert discover_multiscale((data,data,data),data,dt=.02,mode=mode).status=="UNIDENTIFIABLE"


def test_invalid_inputs():
    with pytest.raises(ValueError): multiscale_features(np.ones(151),.02,None,"unknown")
    with pytest.raises(ValueError): multiscale_features(np.ones(20),.02,None,"local")
    with pytest.raises(ValueError): multiscale_features(np.ones(151),-.02,None,"local")
    with pytest.raises(ValueError): multiscale_features(np.ones(151),.02,.1,"spectral")
    with pytest.raises(ValueError): discover_multiscale((np.ones(151),),np.ones(151),dt=.02)
