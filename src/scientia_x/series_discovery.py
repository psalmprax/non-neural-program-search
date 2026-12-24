"""Discover sparse recurrences from an exact series, within a declared degree."""
from dataclasses import dataclass

MAX_DEGREE = 8192


def partitions(degree):
    """Unoptimized generating-function coefficient DP, used as observations."""
    if type(degree) is not int or not 1 <= degree <= MAX_DEGREE:
        raise ValueError("invalid degree")
    a = [1]+[0]*degree
    for k in range(1,degree+1):
        for i in range(k,degree+1):
            a[i] += a[i-k]
    return a


def inverse_prefix(a):
    if (type(a) is not list or not 32 <= len(a) <= 257 or a[0]!=1 or
            any(type(x) is not int for x in a)):
        raise ValueError("expected exact series with unit constant term")
    b = [1]
    for n in range(1,len(a)):
        b.append(-sum(a[n-j]*b[j] for j in range(n)))
    return b


@dataclass(frozen=True)
class Branch:
    start: int
    step: int
    bend: int
    signs: tuple


def discover(a):
    """Infer interleaved quadratic support and periodic coefficients.

    Search 1..4 intertwined support sequences and coefficient periods 1..4.
    Each branch must predict at least two observed offsets beyond fitting.
    """
    inverse = inverse_prefix(a)
    support = [(i,c) for i,c in enumerate(inverse) if i and c]
    for count in range(1,5):
        branches = []
        for j in range(count):
            values = support[j::count]
            if len(values)<5:
                break
            u,v,w = (p for p,_ in values[:3])
            bend = w-2*v+u
            if bend<0:
                break
            if any(p!=u+k*(v-u)+bend*k*(k-1)//2 for k,(p,_) in enumerate(values)):
                break
            signs = [c for _,c in values]
            period = next((p for p in range(1,5) if len(signs)>=2*p and
                           all(c==signs[k%p] for k,c in enumerate(signs))),None)
            if period is None:
                break
            branches.append(Branch(u,v-u,bend,tuple(signs[:period])))
        if len(branches)==count:
            candidate=tuple(branches)
            if coefficients(candidate,len(a)-1)==inverse:
                return candidate
    raise ValueError("no recurrence in the declared grammar")


def coefficients(branches,degree):
    if type(degree) is not int or not 1<=degree<=MAX_DEGREE:
        raise ValueError("invalid degree")
    if type(branches) is not tuple or not 1<=len(branches)<=4:
        raise ValueError("invalid branches")
    out = [1]+[0]*degree
    for b in branches:
        if (type(b) is not Branch or any(type(v) is not int for v in (b.start,b.step,b.bend))
                or b.start<1 or b.step<1 or b.bend<0 or type(b.signs) is not tuple
                or not 1<=len(b.signs)<=4 or any(type(c) is not int or abs(c)!=1 for c in b.signs)):
            raise ValueError("invalid branch")
        n,step,i = b.start,b.step,0
        while n<=degree:
            if out[n]:
                raise ValueError("overlapping supports")
            out[n]=b.signs[i%len(b.signs)]
            n+=step
            step+=b.bend
            i+=1
    return out


def evaluate(branches,degree):
    """Evaluate the conjectured recurrence, using only nonzero coefficients."""
    support=[(j,c) for j,c in enumerate(coefficients(branches,degree)) if j and c]
    a=[1]
    for n in range(1,degree+1):
        value=0
        for offset,coef in support:
            if offset>n:
                break
            value-=coef*a[n-offset]
        a.append(value)
    return a
