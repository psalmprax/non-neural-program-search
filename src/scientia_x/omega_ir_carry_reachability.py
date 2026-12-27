"""Independent word-level reference for public confluent extractor carry.

This re-derives the unhoisted arithmetic recurrence from the published
geometry, single-first e-form, and Ext.prefix/joint_half contract. Never
imports or executes external generator code. It models field values, not
measurement phases, optimized hoist/aligned gate schedules or full DQI
verification. The circuit-level checker must independently align any witness.
"""
from functools import lru_cache

MODULUS = 0x1053
DELTA = 2048

class DomainFailure(ValueError):
    pass

@lru_cache(maxsize=1)
def _tables():
    x=1; exp=[]; log={}
    for i in range(4095):
        exp.append(x); log[x]=i
        x <<= 1
        if x & 4096:x ^= MODULUS
    if x!=1 or len(log)!=4095:raise AssertionError("primitive field generator")
    return exp+exp,log

def fmul(x,y):
    if not x or not y:return 0
    e,l=_tables();return e[l[x]+l[y]]

def finv(x):
    if not x:raise DomainFailure("base zero inverse")
    e,l=_tables();return e[4095-l[x]]

def fsqrt(x):
    if not x:return 0
    e,l=_tables();return e[(l[x]*2048)%4095]

def kmul(x,y):
    a,b=x&4095,x>>12;c,d=y&4095,y>>12
    ac,bd=fmul(a,c),fmul(b,d)
    return (ac ^ fmul(DELTA,bd)) | ((fmul(a^b,c^d)^ac)<<12)

def kscale(x,c):
    return fmul(x&4095,c)|(fmul(x>>12,c)<<12)

def kinv(x):
    if not x:raise DomainFailure("extension zero inverse")
    a,b=x&4095,x>>12
    norm=fmul(a,a)^fmul(a,b)^fmul(DELTA,fmul(b,b))
    return kscale((a^b)|(b<<12),finv(norm))

def ksq(x):return kmul(x,x)

def ksqrt(x):
    b=fsqrt(x>>12)
    return fsqrt((x&4095)^fmul(DELTA,fmul(b,b)))|(b<<12)

def kappa(a):
    t=2*a
    return DELTA^t^fmul(t,t)

def coeff_view(x,a):
    return x^fmul(2*a,x>>12)

@lru_cache(maxsize=1)
def modulus_polynomial():
    # z^2 times q0 q1² ... q16²; q_a = z²+z+kappa(a).
    p=[1]
    for node in [0]+[i for i in range(1,17) for _ in range(2)]:
        out=[0]*(len(p)+2)
        for i,c in enumerate(p):
            out[i]^=fmul(c,kappa(node));out[i+1]^=c;out[i+2]^=c
        p=out
    return tuple([0,0]+p)

def legal_syndromes(errors):
    """Errors are (position, nonzero value) pairs over the exact benchmark GF."""
    errors=tuple(errors)
    if len(errors)>35 or len({p for p,v in errors})!=len(errors) or any(not 0<=p<4095 or not 1<=v<=4095 for p,v in errors):
        raise ValueError("outside Reed-Solomon error support")
    e,l=_tables();s=[]
    for r in range(1,71):
        y=0
        for p,v in errors:y^=e[(l[v]+p*r)%4095]
        s.append(y)
    return tuple(s)

def peval(p,x):
    y=0
    for v in reversed(p):y=kmul(y,x)^v
    return y

def geometry(s):
    if len(s)!=70 or any(not 0<=x<4096 for x in s):raise ValueError("syndrome width")
    u=modulus_polynomial()
    g=[0]*68
    for r,v in enumerate(s,1):
        for j in range(len(u)-r):
            g[j]^=fmul(v,u[j+r])
    derivative=[g[j] if j%2 else 0 for j in range(1,len(g))]
    return tuple((peval(g,(2*a)|(1<<12)),peval(derivative,(2*a)|(1<<12))) for a in range(17))

def query(n,d,head,a,b):
    kp=kappa(a)^kappa(b);p=coeff_view(head,a)
    return kscale(d^kmul(p,n),finv(kp)),n

def wronskian(n,d,w,head,a,b,n_next):
    kp=kappa(a)^kappa(b);ki=finv(kp)
    return kscale(w^kscale(ksq(n),head>>12)^kmul(n_next,n),ki)

def single_e(n,d,e,head,a,b):
    kp=kappa(a)^kappa(b)
    value_at_shift=coeff_view(head,a)^fmul(kp,head>>12)
    e^=kmul(ksqrt(value_at_shift),n)
    n,d=query(n,d,head,a,b)
    return n,d,e

def carry_reference(syndromes,*,reset_node2=True,first_test=19,check_algebra=True):
    """Carry at entry to gauge, using node1 carry erasure and exact old queries.

    check_algebra validates e² == w via an independently propagated formal
    derivative Wronskian after the first single and each double pair.
    """
    y=geometry(syndromes)
    if not y[0][0]:raise DomainFailure("node 0 zero base")
    heads=[coeff_view(kinv(y[0][0]),0)];c=1;trace=[]
    for a in range(1,17):
        if a==2 and reset_node2:c=1
        value,derivative=y[a]
        n,d=kmul(c,value),c
        kp=kappa(0)^kappa(a)
        e=kmul(c,kscale(ksqrt(derivative),fsqrt(kp))^ksqrt(value))
        w=kscale(derivative if c==1 else kmul(ksq(c),derivative),1)
        n0,d0=n,d
        n,d,e=single_e(n,d,e,heads[0],a,0)
        e=kscale(e,finv(kp))
        w=wronskian(n0,d0,w,heads[0],a,0,n)
        if check_algebra and ksq(e)!=w:raise AssertionError("single e/Wronskian disagreement")
        for b in range(1,a):
            A,B=heads[2*b-1:2*b+1]
            e^=kscale(n,fsqrt(A>>12))
            n0,d0=n,d;n,d=query(n,d,A,a,b)
            w=wronskian(n0,d0,w,A,a,b,n)
            n0,d0=n,d;n,d,e=single_e(n,d,e,B,a,b)
            e=kscale(e,finv(kappa(b)^kappa(a)))
            w=wronskian(n0,d0,w,B,a,b,n)
            if check_algebra and ksq(e)!=w:raise AssertionError("double e/Wronskian disagreement")
        fallback=False
        if not n and 2*a-1>=first_test:
            n,d=d,n;fallback=True
        if not n:raise DomainFailure(f"node {a} zero pivot")
        v=kinv(n);P=coeff_view(kmul(d,v),a)
        e=kmul(e,v)^fsqrt(P>>12)
        Q=coeff_view(ksq(kinv(e)) if e else 0,a)
        heads.extend([P,Q]);c=n
        trace.append((a,c,fallback))
    return {'carry':(c&4095,c>>12),'trace':trace,'heads':heads}
