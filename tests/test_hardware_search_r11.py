import pytest
from scientia_x.hardware_rank_space import interval,owner,permute,adaptive_allocation
from scientia_x.hardware_extraction import discover,net

def test_disjoint_and_adaptive():
    sizes=[interval(103,i,11)for i in range(11)]
    assert sizes[0][0]==0 and sizes[-1][1]==103
    assert all(sizes[i][1]==sizes[i+1][0]for i in range(10))
    assert all(lo<=r<hi for r in range(103)for lo,hi in [sizes[owner(103,r,11)]])
    assert len({permute(i,32,7,3)for i in range(32)})==32
    a=adaptive_allocation(100,5,[1,5,0,2]);assert sum(a)==100 and min(a)>=5 and a[1]>a[0]
    with pytest.raises(ValueError):interval(10,0,11)
    with pytest.raises(ValueError):permute(0,32,2,3)

def test_schedule_exact():
    e=[(2,0),(2,1),(0,3),(1,3)]
    a=discover(4,e,128,9)
    assert net(4,e)==net(4,[tuple(x)for l in a["layers"]for x in l])
    assert a["depth"]<=len(e)
    assert all(len(set(q for pair in l for q in pair))==2*len(l)for l in a["layers"])
    with pytest.raises(ValueError):discover(4,[(0,1),(0,1)],12)
