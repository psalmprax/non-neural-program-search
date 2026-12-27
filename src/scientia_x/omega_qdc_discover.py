"""Experimental mathematical front end for bounded Boolean problem specifications."""
from itertools import permutations
from random import Random
from .omega_shannon_xag import synthesize

def anf_from_table(n,table):
    if type(n) is not int or not 1<=n<=12 or type(table) is not int or not 0<=table<1<<(1<<n):
        raise ValueError('truth table domain')
    a=[(table>>i)&1 for i in range(1<<n)]
    for bit in range(n):
        for i in range(1<<n):
            if i>>bit&1:a[i]^=a[i^(1<<bit)]
    return tuple(i for i,v in enumerate(a) if v)

def propose(tables,n,*,orders=8,seed=0):
    """Finite search over mathematical representations (not gate cost)."""
    if not isinstance(tables,(tuple,list)) or not 1<=len(tables)<=16 or type(orders) is not int or not 1<=orders<=32:
        raise ValueError('proposal bounds')
    polys=tuple(anf_from_table(n,t) for t in tables)
    usage=[sum(m>>i&1 for p in polys for m in p) for i in range(n)]
    base=tuple(range(n));ordered=tuple(sorted(base,key=lambda i:(-usage[i],i)))
    seen=[];rng=Random(seed)
    def add(a):
        if a not in seen and len(seen)<orders:seen.append(a)
    for a in (base,base[::-1],ordered,ordered[::-1]):add(a)
    if n<=4:
        for a in permutations(base):add(a)
    else:
        for _ in range(orders*4):
            a=list(base);rng.shuffle(a);add(tuple(a))
    return {'polynomials':polys,'max_degree':max((m.bit_count() for p in polys for m in p),default=0),
            'networks':[synthesize(tables,n,a) for a in seen],'orders':len(seen)}

def algebraic_network(n,polys,*,prefer='frequency'):
    """Locally adaptive polynomial factorization with shared subexpressions.
    Unlike a single Shannon order, every residual polynomial chooses its own
    factor, and common monomial divisors are explicitly extracted.
    """
    from functools import lru_cache
    from functools import reduce
    from operator import and_
    if prefer not in ('frequency','balanced'):raise ValueError('factor policy')
    nodes=[('CONST',0),('CONST',1)]+[('INPUT',i) for i in range(n)];unique={}
    def gate(op,a,b):
        if a==b:return 0 if op=='XOR' else a
        if a>b:a,b=b,a
        if a==0:return b if op=='XOR' else 0
        if a==1 and op=='AND':return b
        key=(op,a,b)
        if key not in unique:
            if len(nodes)>=50000:raise ValueError('factor network budget')
            unique[key]=len(nodes);nodes.append(key)
        return unique[key]
    @lru_cache(maxsize=16384)
    def f(p):
        if not p:return 0
        if p==(0,):return 1
        common=reduce(and_,p)
        if common:
            i=common&-common
            return gate('AND',2+i.bit_length()-1,f(tuple(m^i for m in p)))
        counts=[sum(m>>i&1 for m in p) for i in range(n)]
        opts=[i for i,c in enumerate(counts) if c]
        if not opts:return 1
        i=min(opts,key=lambda j:(-counts[j],j) if prefer=='frequency' else (abs(len(p)-2*counts[j]),-counts[j],j))
        lo=tuple(m for m in p if not m>>i&1)
        hi=tuple(m^(1<<i) for m in p if m>>i&1)
        return gate('XOR',f(lo),gate('AND',2+i,f(hi)))
    outputs=[f(tuple(sorted(p))) for p in polys]
    return {'n':n,'nodes':nodes,'outputs':outputs,'and_count':sum(x[0]=='AND' for x in nodes)}

def sparse_output_frame(n,tables):
    """Greedy invertible output-coordinate transform over Boolean tables."""
    p=[set(anf_from_table(n,t)) for t in tables];ts=list(tables);steps=[]
    def cost(s):return sum(max(0,2*m.bit_count()-3) for m in s),len(s)
    for _ in range(4*len(ts)**2):
        options=[(cost(p[j]^p[i]),i,j) for i in range(len(ts)) for j in range(len(ts)) if i!=j and cost(p[j]^p[i])<cost(p[j])]
        if not options:break
        _,i,j=min(options,key=lambda x:(x[0][0]-cost(p[x[2]])[0],x[0][1]-len(p[x[2]]),x[1:]))
        p[j]^=p[i];ts[j]^=ts[i];steps.append((i,j))
    return {'tables':ts,'steps':steps}
