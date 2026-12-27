"""Exact conditional sampling checks and matched GTC full-measurement timings.

GTC uses factored frame measurement; SCI-X uses conditional path marginals.
Identical random seeds do not imply identical labels across different valid
samplers. A separate independent APEDP conditional threshold implementation
does use the same reveal order and compares labels exactly.
"""
import argparse,json,random,time
from pathlib import Path
from apedp_dyn.vqc_exact_oracle import DenseExact,Exact,E0,E1,ONE,GHZOracle
from axiom_gtc.exact_frame_simulator import FactoredFrameSimulator
from scientia_x.quantum_path_discovery import compile_circuit

def sign(z):
    a,b,c,d=z.c
    if c or d:raise ValueError('independent probability not real')
    if a==0:return (b>0)-(b<0)
    if b==0:return (a>0)-(a<0)
    if (a>0)==(b>0):return 1 if a>0 else -1
    if a*a>2*b*b:return 1 if a>0 else -1
    return 1 if b>0 else -1

def oracle_decision(num,den,rng):
    if num==E0:return 0
    if num==den:return 1
    lower=0
    for k in range(1,257):
        lower=(lower<<1)|rng.getrandbits(1)
        shifted=num*Exact((1<<k,0,0,0))
        left=den*Exact((-lower,0,0,0))
        right=den*Exact((-(lower+1),0,0,0))
        if sign(shifted+left)<=0:return 0
        if sign(shifted+right)>=0:return 1
    raise AssertionError('comparison random bit cap')

def independent_samples(probs,w,shots,seed):
    """Condition directly on independently obtained exact outcome masses."""
    rng=random.Random(seed);ret=[]
    for _ in range(shots):
        prefix=0;parent=E1
        for j in range(w):
            p1=E0;mask=(1<<j)-1
            for label,p in probs.items():
                if label&mask==prefix and label>>j&1:p1=p1+p
            bit=oracle_decision(p1,parent,rng)
            parent=p1 if bit else parent+Exact(tuple(-i for i in p1.c),p1.k)
            prefix|=bit<<j
        ret.append(prefix)
    return ret

def independent_product(n,p,shots,seed):
    rng=random.Random(seed)
    return [sum(oracle_decision(p,E1,rng)<<j for j in range(n)) for _ in range(shots)]

def sample_small(seed):
    r=random.Random(seed);rows=[]
    for trial in range(8):
        n=4;g=[]
        for _ in range(16):
            op=r.choice(['H','S','T','TDG','CCX','CCZ','CX','CZ','SWAP','Y'])
            k=3 if op in ('CCX','CCZ') else 2 if op in ('CX','CZ','SWAP') else 1
            g.append((op,*r.sample(range(n),k)))
        w=r.sample(range(n),3);o=DenseExact(n).run(g);probs=dict(enumerate(o.marginal(w)))
        q=compile_circuit(n,g)
        t=time.perf_counter();a=q.sample(64,w,seed=seed+trial);elapsed=time.perf_counter()-t
        expected=independent_samples(probs,len(w),64,seed+trial)
        if a['labels']!=expected:raise AssertionError('independent exact conditional label mismatch')
        rows.append({'circuit':g,'wires':w,'oracle_probabilities':{k:v.as_json() for k,v in probs.items()},
            'sample':a,'exact_label_agreement':True,'seconds':elapsed})
    return rows

def compare_full(name,n,g,shots,seed,want):
    t=time.perf_counter();q=compile_circuit(n,g);compile_s=time.perf_counter()-t
    t=time.perf_counter();a=q.sample(shots,seed=seed);sampling_s=time.perf_counter()-t
    if a['labels']!=want:raise AssertionError('large exact conditional comparison')
    t=time.perf_counter();f=FactoredFrameSimulator(n).run(g);gtc_compile=time.perf_counter()-t
    t=time.perf_counter();b=f.sample_z(shots,seed=seed);gtc_sample=time.perf_counter()-t
    if len(b)!=shots or any(not 0<=x<1<<n for x in b):raise AssertionError('GTC sample shape')
    if name=='ghz' and any(x not in (0,(1<<n)-1) for x in b):raise AssertionError('GTC GHZ support')
    return {'family':name,'qubits':n,'shots':shots,'scope':'full measurement all wires, identical source gates and shot count; valid samplers use different RNG reveal order',
            'gates':g,'scientia_compile_seconds':compile_s,'scientia_sampling_seconds':sampling_s,'scientia_sample':a,
            'exact_reference_label_agreement':True,'gtc_compile_seconds':gtc_compile,'gtc_sampling_seconds':gtc_sample,
            'gtc_metrics':f.metrics(),'gtc_labels':b,'gtc_label_agreement_not_required':True}
def study(seed):
    n=128;g=[('H',0)]+[('CX',0,j) for j in range(1,n)]+[('T',n-1)]
    ghz={0:Exact(ONE,1),(1<<n)-1:Exact(ONE,1)}
    a=compare_full('ghz',n,g,128,seed,independent_samples(ghz,n,128,seed))
    n=64;g=[g for j in range(n) for g in [('H',j),('T',j),('H',j)]]
    p=DenseExact(1).run([('H',0),('T',0),('H',0)]).probability(1)
    b=compare_full('product_HTH',n,g,4,seed,independent_product(n,p,4,seed))
    return {'scope':'Exact small direct conditional probability comparison; large matched full measurement support and timing. Seeded frequency is statistical. No universal sampling claim.',
        'seed':seed,'small':sample_small(seed+91),'large':[a,b]}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--seed',type=int,default=919223);a=p.parse_args()
    r=study(a.seed);a.out.write_text(json.dumps(r,separators=(',',':'))+'\n')
    print([(x['family'],x['qubits'],x['shots'],x['scientia_compile_seconds'],x['scientia_sampling_seconds'],x['gtc_compile_seconds'],x['gtc_sampling_seconds']) for x in r['large']])
