"""Exact rational interpolation baseline; consistency is not scientific proof."""
from fractions import Fraction
from dataclasses import dataclass

@dataclass(frozen=True)
class BaselineResult:
    status: str
    coefficients: tuple[Fraction,...] | None
    evaluations: int

def interpolate(observations, *, degree=2):
    if type(degree) is not int or not 0<=degree<=8:
        raise ValueError("degree outside bound")
    points={}
    for i,(x,y) in enumerate(observations):
        if i>=4096:
            raise ValueError("observation budget exceeded")
        if type(x) is not int or type(y) is not int or max(abs(x),abs(y))>=2**63:
            raise ValueError("expected bounded exact integers")
        if x in points and points[x]!=y:
            return BaselineResult("CONTRADICTORY",None,0)
        points[x]=y
    if len(points)<degree+1:
        return BaselineResult("INSUFFICIENT",None,0)
    # Lagrange basis, ascending powers, exact rational arithmetic.
    nodes=sorted(points.items())[:degree+1]
    coefficients=[Fraction(0)]*(degree+1)
    for x,y in nodes:
        basis=[Fraction(1)]
        for z,_ in nodes:
            if z==x:
                continue
            next_basis=[Fraction(0)]*(len(basis)+1)
            for k,v in enumerate(basis):
                next_basis[k]-=v*z
                next_basis[k+1]+=v
            basis=[v/(x-z) for v in next_basis]
        for k,v in enumerate(basis):
            coefficients[k]+=y*v
    count=0
    for x,y in sorted(points.items()):
        count+=1
        if evaluate(coefficients,x)!=y:
            return BaselineResult("NO_CONSISTENT_POLYNOMIAL",None,count)
    return BaselineResult("CONSISTENT",tuple(coefficients),count)

def evaluate(coefficients,x):
    result=Fraction(0)
    for c in reversed(coefficients):
        result=result*x+c
    return result
