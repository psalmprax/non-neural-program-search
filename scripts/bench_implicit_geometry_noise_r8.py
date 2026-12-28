"""Matched noisy chart discovery; exact clean oracle never used during fit."""
import argparse,json,math,time,random
from pathlib import Path
import numpy as np
import sympy as sp
from scientia_x.implicit_noisy_geometry import discover_noisy,verify_noisy

def generate(family,seed,sigma,permutation=None):
    rng=np.random.default_rng(seed);random_perm=rng.permutation(7).tolist();perm=random_perm if permutation is None else list(permutation);blocks=[]
    for split,n in enumerate((384,128,128,128)):
        u=rng.uniform(-1.3,1.3,(n,7))
        if split==2:u=rng.uniform(-2.2,2.2,(n,7))
        x,y=u[:,0],u[:,1]
        if family=='product':u[:,2]=x*y+.5*x*x
        elif family=='rational':
            # Avoid singular denominators on all regimes.
            u[:,2]=(2*x*x-y+1)/(3+x)
        elif family=='cubic':u[:,2]=x*x*x+x*y+y*y
        elif family=='circle':
            theta=rng.uniform(-math.pi,math.pi,n);u[:,0]=1.5+np.cos(theta);u[:,1]=-.5+np.sin(theta)
        elif family=='irrational':u[:,2]=np.sqrt(2)*x*y+.37*x*x
        elif family!='null':raise ValueError(family)
        blocks.append(u[:,perm]+rng.normal(0,sigma,(n,7)))
    v=sp.symbols('x0:7');x,y,z=v[perm.index(0)],v[perm.index(1)],v[perm.index(2)]
    truth={'product':2*z-2*x*y-x*x,'rational':(3+x)*z-2*x*x+y-1,
           'cubic':z-x*x*x-x*y-y*y,'circle':4*(x-sp.Rational(3,2))**2+4*(y+sp.Rational(1,2))**2-4,'null':None,'irrational':None}[family]
    return blocks,perm,v,None if truth is None else sp.Poly(sp.expand(truth),*v).primitive()[1]

def matches(row,vars,truth):
    if truth is None:return False
    p=sp.Poly(sum(c*sp.prod(vars[i]**e[j] for j,i in enumerate(row['scope'])) for e,c in row['terms']),*vars).primitive()[1]
    return p==truth or p==-truth

def one(family,seed,sigma):
    blocks,perm,v,truth=generate(family,seed,sigma);results={}
    for mode in ('tls','irls','lattice','moment'):
        start=time.perf_counter();p=discover_noisy(blocks[0],[sigma]*7,mode=mode);dt=time.perf_counter()-start
        z=verify_noisy(p,blocks[0],adjudication=blocks[1],forward=blocks[2],replication=blocks[3])
        admitted=[q for q in z['statuses'] if q['admitted']]
        correct=sum(matches(q,v,truth) for q in admitted)
        results[mode]=dict(discovery_seconds=dt,proposal=p,verification=z,exact_oracle_matches=correct,
                           non_oracle_admissions=len(admitted)-correct)
    print(family,seed,sigma,[(m,z['exact_oracle_matches'],z['non_oracle_admissions']) for m,z in results.items()],flush=True)
    return dict(family=family,seed=seed,noise_sigma=sigma,truth=None if truth is None else str(truth.as_expr()),permutation=perm,results=results)

def main():
    a=argparse.ArgumentParser();a.add_argument('--out',required=True,type=Path);v=a.parse_args()
    rows=[]
    for j,f in enumerate(('product','rational','circle','cubic','null','irrational')):
        for k,sigma in enumerate((.001,.005,.02,.05)):
            for seed in (928501+j*100+k*10,928502+j*100+k*10):
                rows.append(one(f,seed,sigma))
                v.out.write_text(json.dumps(dict(scope="synthetic calibrated Gaussian noise; fixed integer prior and independent regime validation",rows=rows),indent=2,allow_nan=False)+'\n')
if __name__=='__main__':main()
