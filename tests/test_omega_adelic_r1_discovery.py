import pytest
from scientia_x.omega_adelic_discovery import discover_anf,counterexample_refine
def test_definition():
    r=counterexample_refine(6,[0,1,2],lambda x:((x&3)==3)^bool(x&8),2)
    assert r['terms']==[8,3]
    with pytest.raises(ValueError):discover_anf(2,[(0,0),(0,1)])
