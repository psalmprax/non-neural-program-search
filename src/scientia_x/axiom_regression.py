"""Bounded polynomial least squares using scaled Vandermonde and Householder QR."""
import math
from dataclasses import dataclass

@dataclass(frozen=True)
class Regression:
    coefficients: tuple
    center: float
    scale: float
    rss: float
    n: int
    def predict(self,x):
        z=(x-self.center)/self.scale
        y=0.
        for c in reversed(self.coefficients):
            y=y*z+c
        return y

def fit(points,degree=2):
    if type(degree) is not int or not 0<=degree<=8:
        raise ValueError("invalid degree")
    rows=[]
    for x,y in points:
        if len(rows)>=4096 or any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or abs(v)>1e12 for v in (x,y)):
            raise ValueError("invalid observation or budget")
        rows.append((float(x),float(y)))
    n=len(rows)
    p=degree+1
    if n<p or len({x for x,y in rows})<p:
        raise ValueError("insufficient distinct inputs")
    lo=min(x for x,y in rows); hi=max(x for x,y in rows)
    center=lo+(hi-lo)/2
    scale=max(abs(x-center) for x,y in rows) or 1.
    a=[[( (x-center)/scale )**j for j in range(p)] for x,y in rows]
    b=[y for x,y in rows]
    for k in range(p):
        v=[a[i][k] for i in range(k,n)]
        norm=math.hypot(*v)
        if norm<=1e-12*math.sqrt(n):
            raise ValueError("numerically rank deficient")
        v[0]+=math.copysign(norm,v[0])
        vn=math.hypot(*v)
        v=[z/vn for z in v]
        for j in range(k,p):
            d=2*math.fsum(v[i-k]*a[i][j] for i in range(k,n))
            for i in range(k,n):
                a[i][j]-=d*v[i-k]
        d=2*math.fsum(v[i-k]*b[i] for i in range(k,n))
        for i in range(k,n):
            b[i]-=d*v[i-k]
    c=[0.]*p
    for i in reversed(range(p)):
        c[i]=(b[i]-math.fsum(a[i][j]*c[j] for j in range(i+1,p)))/a[i][i]
    model=Regression(tuple(c),center,scale,0.,n)
    return Regression(tuple(c),center,scale,math.fsum((model.predict(x)-y)**2 for x,y in rows),n)
