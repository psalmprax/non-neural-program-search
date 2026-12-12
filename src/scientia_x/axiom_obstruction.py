"""ODE-X development 001: bounded counterexample-driven representation synthesis.

Public exact integer sequence laboratory, not a discovery or novelty certificate.
A candidate is an affine lag operator, discovered from observations, with bounded
integer coefficients. No future observations or task labels enter synthesis.
"""
from dataclasses import dataclass
from fractions import Fraction
from itertools import product

BOUND = 2
MAX_ORDER = 3
MAX_POINTS = 64
MAX_ABS = 10**12
METHODS = ("exhaustive", "direct", "obstruction")

class Exhausted(Exception):
    pass

@dataclass
class Work:
    limit: int
    units: int = 0
    candidate_visits: int = 0
    row_checks: int = 0
    algebra_ops: int = 0

    def charge(self, field, n=1):
        if self.units+n > self.limit:
            raise Exhausted
        self.units += n
        setattr(self, field, getattr(self, field)+n)

def checked(values):
    values = tuple(values)
    if not 1 <= len(values) <= MAX_POINTS or any(
        type(v) is not int or abs(v) > MAX_ABS for v in values
    ):
        raise ValueError("invalid bounded integer sequence")
    return values

def rows(values, order):
    # Coefficients are (intercept, lag1, ..., lag_order).
    return [(t, (1,)+tuple(values[t-j] for j in range(1,order+1)), values[t])
            for t in range(order,len(values))]

def mismatch(candidate, equations, work):
    for t, xs, y in equations:
        work.charge("row_checks",len(xs))
        predicted = sum(a*b for a,b in zip(candidate,xs))
        if predicted != y:
            return dict(index=t, candidate=list(candidate), predicted=predicted, observed=y)
    return None

def reduce_rows(equations, width, work):
    # Exact rational Gaussian elimination; no floating point rank decisions.
    matrix = [[Fraction(x) for x in xs+(y,)] for _,xs,y in equations]
    pivots = []
    pos = 0
    for col in range(width):
        pivot = None
        for i in range(pos,len(matrix)):
            work.charge("algebra_ops")
            if matrix[i][col]:
                pivot = i
                break
        if pivot is None:
            continue
        matrix[pos],matrix[pivot] = matrix[pivot],matrix[pos]
        row = matrix[pos]
        factor = row[col]
        work.charge("algebra_ops",width+1)
        matrix[pos] = [v/factor for v in row]
        for i in range(len(matrix)):
            if i == pos:
                continue
            work.charge("algebra_ops")
            f = matrix[i][col]
            if f:
                work.charge("algebra_ops",2*(width+1))
                matrix[i] = [a-f*b for a,b in zip(matrix[i],matrix[pos])]
        pivots.append(col)
        pos += 1
    for row in matrix:
        work.charge("algebra_ops",width+1)
        if not any(row[:width]) and row[-1]:
            return None, ()
    return matrix[:pos], tuple(pivots)

def feasible(equations, width, work):
    matrix,pivots = reduce_rows(equations,width,work)
    if matrix is None:
        return
    free = [j for j in range(width) if j not in pivots]
    for vals in product(range(-BOUND,BOUND+1),repeat=len(free)):
        work.charge("candidate_visits")
        candidate = [Fraction(0)]*width
        for j,v in zip(free,vals):
            candidate[j] = Fraction(v)
        for row,j in zip(matrix,pivots):
            work.charge("algebra_ops",2*len(free)+1)
            candidate[j] = row[-1]-sum(row[k]*candidate[k] for k in free)
        if all(v.denominator==1 and abs(v)<=BOUND for v in candidate):
            yield tuple(int(v) for v in candidate)

def solve_order(equations, order, method, work, trace):
    width = order+1
    if method == "exhaustive":
        found=[]
        for c in product(range(-BOUND,BOUND+1),repeat=width):
            work.charge("candidate_visits")
            if mismatch(c,equations,work) is None:
                found.append(c)
                if len(found)==2:
                    break
        return found
    if method == "direct":
        found=[]
        for c in feasible(equations,width,work):
            found.append(c)
            if len(found)==2:
                break
        return found
    # Counterexample-guided constraint acquisition: only a witnessed failure
    # can expand the active constraints. All candidates still face all training rows.
    active=[]
    while True:
        found=[]
        witness=None
        for c in feasible(active,width,work):
            witness=mismatch(c,equations,work)
            if witness is not None:
                break
            found.append(c)
            if len(found)==2:
                return found
        if witness is None:
            return found
        t=witness["index"]
        if any(row[0]==t for row in active):
            raise RuntimeError("active constraint violated")
        active.append(next(row for row in equations if row[0]==t))
        trace.append(dict(order=order,active_count=len(active),**witness))

def discover(training, method="obstruction", budget=100000):
    values=checked(training)
    if method not in METHODS or type(budget) is not int or not 1<=budget<=1000000:
        raise ValueError("invalid method or work budget")
    work=Work(budget)
    trace=[]
    candidate=None
    order=None
    status="INSUFFICIENT" if len(values)<3 else "NO_CANDIDATE"
    try:
        if len(values)>=3:
            for k in range(1,min(MAX_ORDER,len(values)-1)+1):
                order=k
                result=solve_order(rows(values,k),k,method,work,trace)
                if result:
                    status="CONSISTENT" if len(result)==1 else "MULTIPLE"
                    candidate=list(result[0]) if len(result)==1 else None
                    break
    except Exhausted:
        status="UNRESOLVED_BUDGET"
        candidate=None
    return dict(method=method,status=status,order=order,candidate=candidate,
                complete=status!="UNRESOLVED_BUDGET" and status!="INSUFFICIENT",
                work=vars(work),obstructions=trace)
