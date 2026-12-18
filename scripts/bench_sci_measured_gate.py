"""Measured oracle route gate, dev-only. Run beside opaque ridge pilot."""
from fractions import Fraction as F
from collections import defaultdict
from itertools import product
from time import process_time_ns
import json
import sympy as S
import bench_sci_opaque_ridge as core

HORIZON=100
MARGIN=F(1,100)
SIZE=16
class RouteUnavailable(Exception):pass

def gate(prefix):
    costs={}
    for arm in ('adaptive','progressive-fixed'):
        rs=[x[arm] for x in prefix]
        costs[arm]=(sum(r['queries'] for r in rs),
                    sum(r['elapsed_ns']-r['oracle_ns'] for r in rs))
    total_latency=sum(r[arm]['oracle_ns'] for r in prefix for arm in costs)
    latency=F(total_latency,sum(v[0] for v in costs.values()))
    calibration=sum(r[arm]['elapsed_ns'] for r in prefix for arm in costs)
    estimate={arm:(q*latency+overhead)/len(prefix) for arm,(q,overhead) in costs.items()}
    burden=F(calibration,HORIZON)
    choose=estimate['adaptive']+burden < (1-MARGIN)*estimate['progressive-fixed']
    return ('adaptive' if choose else 'progressive-fixed'),dict(
        expected_full_calibration_ns=calibration,amortized_ns=int(burden),latency_ns=int(latency),
        estimates_ns={k:int(v) for k,v in estimate.items()})

def direct_oracle(poly):
    return lambda x,y:F(poly.eval({core.X:x,core.Y:y}))

def dense_oracle(poly,n=SIZE):
    # Companion-like first block is determinant-equivalent to the input;
    # unit triangular basis changes produce a dense exact matrix oracle.
    l=S.eye(n);r=S.eye(n)
    for i in range(n):
        for j in range(i):
            l[i,j]=((i+2*j)%5)-2 or 1
            r[j,i]=((2*i+j)%7)-3 or 1
    base=S.eye(n);base[:4,:4]=S.zeros(4)
    for i in range(3):base[i,i+1]=-1
    c4=poly.coeff_monomial(core.X**4)
    slope=S.zeros(n)
    for i in range(3):slope[i,i]=1
    slope[3,3]=c4
    left_base=l*base*r
    left_slope=l*slope*r
    # Perturbations in the fourth companion row; after changing basis they
    # become outer products, reused by the oracle evaluator.
    row_components=[l[:,3]*r[j,:] for j in range(4)]
    p=[tuple(F(poly.coeff_monomial(core.X**i*core.Y**j)) for j in range(5)) for i in range(4)]
    def oracle(x,y):
        row=[sum(c*y**i for i,c in enumerate(co)) for co in p]
        m=left_base+x*left_slope
        for c,mat in zip(row,row_components,strict=True):
            if c:m+=S.Rational(c.numerator,c.denominator)*mat
        return F(m.det(method='domain-ge'))
    # Free harness prechecks prove key sample values for input construction;
    # each route still pays every evaluation its own algorithm requests.
    for x,y in ((0,0),(1,1),(2,2)):
        assert oracle(x,y)==direct_oracle(poly)(x,y)
    return oracle

def measured(oracle,route,force_fallback=False):
    cache={};ns=0
    def lookup(x,y):
        nonlocal ns
        if (x,y) not in cache:
            start=process_time_ns()
            cache[x,y]=oracle(x,y)
            ns+=process_time_ns()-start
        return cache[x,y]
    def limited(x,y):
        if len(cache)>=7 and (x,y) not in cache:raise RouteUnavailable()
        return lookup(x,y)
    start=process_time_ns()
    fallback=False
    try:
        row=core.solve(limited if force_fallback else lookup,route)
    except RouteUnavailable:
        fallback=True
        row=core.solve(lookup,'progressive-fixed')
    duration=process_time_ns()-start
    assert row['selected'] is None or set(cache)==set(core.TRI)
    return dict(selected=row['selected'],queries=len(cache),points=list(cache),
                oracle_ns=ns,elapsed_ns=duration,fallback=fallback)

def main():
    worlds=list(core.worlds())
    seen=defaultdict(int)
    records=[]
    for i,(family,poly,expected) in enumerate(worlds):
        seen[family]+=1
        prefix=seen[family]%2==1
        for backend,factory in (('direct',direct_oracle),('dense-det16',dense_oracle)):
            records.append(dict(index=i,family=family,prefix=prefix,backend=backend,
                                oracle=factory(poly),expected=expected))
    print(json.dumps(dict(seed=core.SEED,horizon=HORIZON,margin=str(MARGIN),size=SIZE,
                          notes='alternate cases within each family, prefix first, no artificial wait')))
    for backend in ('direct','dense-det16'):
        subset=[r for r in records if r['backend']==backend]
        prefix=[]
        for r in sorted(subset,key=lambda r:(not r['prefix'],r['index'])):
            arms=('adaptive','progressive-fixed')
            evidence={arm:measured(r['oracle'],arm) for arm in arms[r['index']%2:]+arms[:r['index']%2]}
            want=None if r['expected'] is None else list(map(str,r['expected']))
            if r['prefix']:
                prefix.append(evidence)
            else:
                choice,details=gate(prefix)
                evidence['gated']=measured(r['oracle'],choice)
            assert all(x['selected']==want for x in evidence.values())
            print(json.dumps(dict(backend=backend,index=r['index'],family=r['family'],prefix=r['prefix'],
                                  arms=evidence),sort_keys=True,separators=(',',':')))
        choice,details=gate(prefix)
        control=next(r for r in subset if not r['prefix'] and r['expected'])
        fallback=measured(control['oracle'],'adaptive',force_fallback=True)
        assert fallback['fallback'] and fallback['queries']==15
        assert fallback['selected']==list(map(str,control['expected']))
        print(json.dumps(dict(backend=backend,route_choice=choice,details=details,forced_fallback=fallback),sort_keys=True))

if __name__=='__main__':main()
