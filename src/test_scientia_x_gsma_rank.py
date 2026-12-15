from copy import deepcopy
from fractions import Fraction as F
from random import Random
import pytest
from scientia_x.gsma_rank import certify_rank, verify_rank


def poly(a):
    return [[[i,j],str(c)] for i,row in enumerate(a) for j,c in enumerate(row) if c]


def check(a,r):
    p=poly(a)
    out=certify_rank(p,dimension=2,mask=1)
    assert out['status']=='EXACT_RANK' and out['rank']==r
    cert=out['certificate']
    assert verify_rank(p,cert,dimension=2,mask=1)['rank']==r
    assert out==certify_rank(p,dimension=2,mask=1)
    return p,out


def test_known_ranks_and_zero():
    check([],0)
    check([[2]],1)
    check([[1,2],[3,6]],1)
    check([[0,1],[1,0]],2)
    check([[1,2,3],[2,4,6],[1,0,1]],2)
    check([[1,0,0],[0,2,0],[0,0,3]],3)


def test_constructed_rational_rank_families():
    rng=Random(17051)
    for r in (1,2,3,4):
        for _ in range(25):
            # Unit triangular leading minors of L and R force rank r.
            l=[[F(int(i==j)) if i<r and j>=i else F(rng.randint(-3,3),rng.randint(1,3)) for j in range(r)] for i in range(4)]
            b=[[F(int(i==j)) if j<r and i>=j else F(rng.randint(-3,3),rng.randint(1,3)) for j in range(4)] for i in range(r)]
            a=[[sum((l[i][k]*b[k][j] for k in range(r)),F(0)) for j in range(4)] for i in range(4)]
            check(a,r)


def test_forged_rank_certificates_and_claims():
    p,out=check([[1,2],[3,6]],1)
    cert=out['certificate']
    bad=deepcopy(cert); bad['inverse'][0][0]='2'
    assert verify_rank(p,bad,dimension=2,mask=1)['status']=='REJECTED'
    bad=dict(cert,rank=0,rows=[],cols=[],inverse=[])
    assert verify_rank(p,bad,dimension=2,mask=1)['status']=='REJECTED'
    changed=poly([[1,2],[3,7]])
    assert verify_rank(changed,cert,dimension=2,mask=1)['status']=='REJECTED'
    # Even binding the valid changed-input hash cannot make the old rank true.
    changed_cert=certify_rank(changed,dimension=2,mask=1)['certificate']
    assert verify_rank(changed,dict(cert,pin=changed_cert['pin']),dimension=2,mask=1)['status']=='REJECTED'
    with pytest.raises(ValueError): verify_rank(p,dict(cert,rank=True),dimension=2,mask=1)
    with pytest.raises(ValueError): verify_rank(p,dict(cert,rows=[True]),dimension=2,mask=1)


def test_budgets_and_partition():
    p,out=check([[1,2],[3,7]],2)
    for cap in range(1,out['work']):
        fail=certify_rank(p,dimension=2,mask=1,max_ops=cap)
        assert fail['status']=='UNRESOLVED' and 'certificate' not in fail and fail['work']<=cap
    assert certify_rank(p,dimension=2,mask=1,max_ops=out['work'])==out
    for cap in range(1,out['verification_work']):
        fail=verify_rank(p,out['certificate'],dimension=2,mask=1,max_ops=cap)
        assert fail['status']=='UNRESOLVED' and 'rank' not in fail
    with pytest.raises(ValueError): certify_rank(p,dimension=2,mask=2)
    # Four-variable product has rank one on the correct bipartition,
    # but rank two on the incorrect axis-zero split.
    q=[[list(e),'1'] for e in sorted(((1,1,0,0),(1,0,1,0),(0,1,0,1),(0,0,1,1)))]
    assert certify_rank(q,dimension=4,mask=9)['rank']==1
    assert certify_rank(q,dimension=4,mask=1)['rank']==2
