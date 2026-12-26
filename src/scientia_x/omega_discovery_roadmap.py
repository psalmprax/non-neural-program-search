"""Experimental exact sparse-law discovery, arithmetic program synthesis and CSS proposals.

No production acceptance; observations can be exact int/Fraction values only.
"""
from fractions import Fraction
from itertools import combinations, product
from functools import lru_cache
from random import Random


def monomials(n, degree):
    if type(n) is not int or type(degree) is not int or not 1 <= n <= 4 or not 0 <= degree <= 4:
        raise ValueError('bounded dictionary')
    return tuple(sorted((e for e in product(range(degree+1), repeat=n) if sum(e)<=degree), key=lambda e:(sum(e),e)))


def _q(x):
    if type(x) is int or isinstance(x, Fraction):
        q=Fraction(x)
        if max(q.numerator.bit_length(), q.denominator.bit_length())<=256:return q
    raise ValueError('exact bounded rational required')


def _solve(A,y):
    m=len(A);n=len(A[0]);a=[list(r)+[v] for r,v in zip(A,y)];p=0;cols=[]
    for j in range(n):
        k=next((k for k in range(p,m) if a[k][j]),None)
        if k is None:continue
        a[p],a[k]=a[k],a[p];d=a[p][j];a[p]=[x/d for x in a[p]]
        for k in range(m):
            if k!=p and a[k][j]:
                d=a[k][j];a[k]=[x-d*z for x,z in zip(a[k],a[p])]
        cols.append(j);p+=1
    if any(not any(r[:-1]) and r[-1] for r in a):return 'inconsistent',None
    if p<n:return 'ambiguous',None
    x=[Fraction(0)]*n
    for k,j in enumerate(cols):x[j]=a[k][-1]
    return 'unique',tuple(x)


def _mon(point,e):
    v=Fraction(1)
    for x,k in zip(point,e):v*=x**k
    return v


def discover(points, targets, degree=3, *, max_terms=4, budget=400, prior=()):
    """Find exact bounded laws. Full dictionary rank is decisive; otherwise enumerate supports.

    Returns candidates, ambiguity and trials; no evaluation or holdout exposure.
    A prior is merely a search-order hint, never a proof or a pruning rule.
    """
    points=tuple(tuple(_q(x) for x in row) for row in points);targets=tuple(_q(x) for x in targets)
    if not points or len(points)!=len(targets) or len(points)>256 or any(len(r)!=len(points[0]) for r in points):raise ValueError('observations')
    basis=monomials(len(points[0]),degree)
    if type(max_terms) is not int or not 1<=max_terms<=min(len(basis),8) or type(budget) is not int or not 1<=budget<=10000:raise ValueError('budget')
    A=[tuple(_mon(x,e) for e in basis) for x in points];status,x=_solve(A,targets)
    def poly(support,coef):return tuple((basis[i],c) for i,c in zip(support,coef) if c)
    if status=='inconsistent':return {'status':'INCONSISTENT','candidates':(), 'trials':1,'complete':True}
    if status=='unique':
        p=poly(range(len(basis)),x)
        return {'status':'UNIQUE' if len(p)<=max_terms else 'OUTSIDE_SPARSITY', 'candidates':(p,) if len(p)<=max_terms else (), 'trials':1,'complete':True}
    # Inspect the hinted support first, but still check all supports within the budget.
    hints=[]
    for raw in prior:
        try:s=tuple(sorted({basis.index(tuple(e)) for e in raw}))
        except ValueError:continue
        if 0<len(s)<=max_terms and s not in hints:hints.append(s)
    trials=1;candidates=set();underdetermined=False;seen=set()
    def supports():
        yield from hints
        for k in range(1,max_terms+1):yield from combinations(range(len(basis)),k)
    for s in supports():
        if s in seen:continue
        if trials>=budget:break
        seen.add(s);trials+=1
        st,v=_solve([[row[i] for i in s] for row in A],targets)
        if st=='ambiguous':underdetermined=True
        if st=='unique':candidates.add(poly(s,v))
    else:
        if not any(targets):candidates.add(())
        return {'status':'UNIQUE_WITHIN_SPARSITY' if len(candidates)==1 and not underdetermined else 'AMBIGUOUS' if candidates or underdetermined else 'NO_SPARSE_LAW','candidates':tuple(sorted(candidates)), 'trials':trials,'complete':True}
    return {'status':'BUDGET_SPENT','candidates':tuple(sorted(candidates)), 'trials':trials,'complete':False}


def _const(x):return ('c',Fraction(x))
def _add(a,b):
    if a==_const(0):return b
    if b==_const(0):return a
    return ('+',a,b)
def _mul(a,b):
    if a==_const(0) or b==_const(0):return _const(0)
    if a==_const(1):return b
    if b==_const(1):return a
    return ('*',a,b)


def program_cost(tree):
    """Count unique arithmetic DAG nodes, including reuse of identical subtrees."""
    seen=set()
    def visit(t):
        if t in seen:return
        seen.add(t)
        if t[0] in ('+','*'):
            visit(t[1]);visit(t[2])
    visit(tree)
    return sum(t[0] in ('+','*') for t in seen)


def synthesize(poly, *, strategy='search', max_states=2000):
    """Multivariate recursive factorization, memoized within a hard state budget."""
    poly=tuple(sorted((tuple(e),_q(c)) for e,c in poly))
    if not poly:return {'tree':_const(0),'ops':0,'states':0,'complete':True}
    n=len(poly[0][0]);basis=set(monomials(n,4))
    if any(e not in basis or any(type(x) is not int for x in e) for e,c in poly) or len({e for e,c in poly})!=len(poly):raise ValueError('polynomial')
    poly=tuple((e,c) for e,c in poly if c)
    if strategy not in ('expanded','greedy','search') or type(max_states) is not int or not 1<=max_states<=10000:raise ValueError('strategy')
    states=0;truncated=False;memo={}
    def expanded(p):
        result=_const(0)
        for e,c in p:
            term=_const(c)
            for i,k in enumerate(e):
                for _ in range(k):term=_mul(term,('x',i))
            result=_add(result,term)
        return result
    def go(p):
        nonlocal states,truncated
        if p in memo:return memo[p]
        if states>=max_states:
            truncated=True;return expanded(p)
        states+=1
        if not p:return _const(0)
        best=expanded(p)
        active=[i for i in range(n) if any(e[i] for e,c in p)]
        if strategy=='expanded' or not active:memo[p]=best;return best
        if strategy=='greedy':active=[max(active,key=lambda i:(sum(e[i]>0 for e,c in p),sum(e[i] for e,c in p),-i))]
        for i in active:
            tail=[];rest=[]
            for e,c in p:
                if e[i]:tail.append((e[:i]+(e[i]-1,)+e[i+1:],c))
                else:rest.append((e,c))
            t=_add(_mul(('x',i),go(tuple(sorted(tail)))),go(tuple(rest)))
            if (program_cost(t),repr(t))<(program_cost(best),repr(best)):best=t
        memo[p]=best;return best
    t=go(poly);return {'tree':t,'ops':program_cost(t),'states':states,'complete':not truncated}


def _span(rows):
    s={0}
    for x in rows:s |= {x^z for z in s}
    return s


def css_candidates(n,rx,rz,*,trials=128,seed=1,strategy='orthogonal'):
    """Propose small CSS check spaces, guaranteeing commutation by construction.

    Candidate distances are not trusted here; independent APEDP adjudication follows.
    """
    if any(type(x) is not int for x in (n,rx,rz,trials,seed)) or not 3<=n<=10 or not 1<=rx or not 1<=rz or rx+rz>=n or not 1<=trials<=4096:raise ValueError('CSS bounds')
    if strategy not in ('orthogonal','self_orthogonal') or (strategy=='self_orthogonal' and (rx!=rz or n%2==0)):raise ValueError('CSS strategy')
    rng=Random(seed);out=[]
    for _ in range(trials):
        x=[]
        for _ in range(rx):
            span=_span(x)
            pool=[v for v in range(1,1<<n) if v not in span and (strategy=='orthogonal' or (not v.bit_count()%2 and all(not (v&w).bit_count()%2 for w in x)))]
            if not pool:break
            x.append(rng.choice(pool))
        if len(x)!=rx:continue
        if strategy=='self_orthogonal':
            out.append((tuple(x),tuple(x)));continue
        z=[];orth=[v for v in range(1,1<<n) if all((v&w).bit_count()%2==0 for w in x)]
        for _ in range(rz):
            span=_span(z);z.append(rng.choice([v for v in orth if v not in span]))
        out.append((tuple(x),tuple(z)))
    return tuple(out)
