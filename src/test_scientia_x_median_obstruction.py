from fractions import Fraction
from itertools import product
from math import comb
import pytest
from scientia_x.median_obstruction import _interval, assess_median


def blocks(offset, coefficients):
    return [[(x,y,3+x*x-7*y+b*x*y)
             for x,y in product((offset+2*i,offset+2*i+1),(1,3))]
            for i,b in enumerate(coefficients)]


def test_replication_and_contamination():
    values=[4]*14+[-1000,1000]
    a=blocks(-64,values)
    b=blocks(0,values)
    r=assess_median(a,b,degree=2,target=(1,1),contamination=2)
    assert r["status"]=="REPLICATED_MEDIAN_COEFFICIENT"
    assert r["training_interval"]==r["holdout_interval"]==("4","4")
    shifted=assess_median(a,blocks(0,[-4]*16),degree=2,target=(1,1),contamination=2)
    assert shifted["status"]=="UNRESOLVED"
    assert shifted["training_interval"]==r["training_interval"]


def test_asymmetric_and_null():
    a=blocks(-64,[4]*10+[3]*2+[100]*4)
    b=blocks(0,[4]*10+[2]*2+[200]*4)
    assert assess_median(a,b,degree=2,target=(1,1))["status"]=="REPLICATED_MEDIAN_COEFFICIENT"
    r=assess_median(blocks(-64,[0]*16),b,degree=2,target=(1,1))
    assert r["holdout_evaluations"]==0


def test_exhaustive_sign_count_with_adversarial_replacement():
    n=12
    alpha=Fraction(1,16)
    c=1
    failures=0
    for j in range(n+1):
        clean=[-1]*j+[1]*(n-j)
        intervals=[]
        for i in range(n):
            for value in (-100,100):
                changed=clean[:]
                changed[i]=value
                intervals.append(_interval(changed,alpha,c))
        if any(not (a<=0<=b) for a,b in intervals):
            failures+=comb(n,j)
    assert Fraction(failures,2**n)<=alpha


def test_insufficient_and_overlap():
    assert _interval([1]*8,Fraction(1,32),4) is None
    a=blocks(-64,[4]*16)
    with pytest.raises(ValueError):
        assess_median(a,a,degree=2,target=(1,1))
