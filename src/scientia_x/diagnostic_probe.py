"""Bounded-work CPU scheduling probe; descriptive cross-scope prediction only."""
from fractions import Fraction
import time
import hashlib
import json


def digest(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def probe():
    # Fixed work, not a hard physical time limit; runs in supervisor thread.
    start=time.monotonic_ns(); cpu=time.thread_time_ns(); x=1
    for _ in range(150000):
        x=(1664525*x+1013904223)&0xffffffff
    c=max(1,(time.thread_time_ns()-cpu+999)//1000)
    w=max(1,(time.monotonic_ns()-start+999)//1000)
    return dict(cpu_us=c,wall_us=w,checksum=x)


def _time(v):
    if type(v) is not int or v<=0: raise ValueError('positive timing required')
    return v


def feature(p):
    return int(2*_time(p['wall_us'])>=3*_time(p['cpu_us']))


def label(receipt):
    if receipt is None: raise ValueError('pending receipt')
    if type(receipt['complete']) is not bool or (receipt['status']=='COMPLETE')!=receipt['complete']:
        raise ValueError('invalid receipt')
    if not receipt['complete']: return 1
    return int(2*_time(receipt['wall_us'])>=3*_time(receipt['cpu_us']))


def observations(scope,records,probes):
    if not isinstance(scope,str) or not scope or not 1<=len(records)==len(probes)<=128: raise ValueError('scope/length')
    out=[]
    for i,((rid,s,arm,c,w,r),p) in enumerate(zip(records,probes),1):
        if rid!=i or s!=scope or arm!='compact': raise ValueError('dedicated scope required')
        if p['trial_id']!=rid or p['checksum']!=360220017: raise ValueError('probe binding/checksum')
        out.append((feature(p),label(r)))
    return out


def fit(scope,records,probes):
    pairs=observations(scope,records,probes)
    n=len(pairs); total=sum(y for _,y in pairs)
    conditional=[]; counts=[]
    for x in (0,1):
        ys=[y for f,y in pairs if f==x]; counts.append(len(ys))
        p=Fraction(sum(ys)+1,len(ys)+2) if ys else Fraction(total+1,n+2)
        conditional.append((p.numerator,p.denominator))
    base=Fraction(total+1,n+2)
    body=dict(scope=scope,n=n,counts=counts,conditional=conditional,baseline=(base.numerator,base.denominator),
              evidence=digest((records,probes)),status='DESCRIPTIVE_MODEL_ONLY')
    return dict(body,digest=digest(body))


def evaluate(model,records,probes,*,scope):
    if digest({k:v for k,v in model.items() if k!='digest'})!=model.get('digest'): raise ValueError('model digest')
    if scope==model['scope']: raise ValueError('separate evaluation scope required')
    pairs=observations(scope,records,probes); n=len(pairs)
    def brier(pred):
        q=sum((pred(x)-y)**2 for x,y in pairs)/n
        return q.numerator,q.denominator
    worker_cpu=sum(r[-1]['cpu_us'] for r in records if r[-1]['complete'])
    worker_wall=sum(r[-1]['wall_us'] for r in records if r[-1]['complete'])
    return dict(n=n,adverse=sum(y for _,y in pairs),features=sum(x for x,_ in pairs),
                brier_probe=brier(lambda x:Fraction(*model['conditional'][x])),
                brier_baseline=brier(lambda x:Fraction(*model['baseline'])),
                noncompletions=sum(not r[-1]['complete'] for r in records),
                probe_cpu_us=sum(p['cpu_us'] for p in probes),probe_wall_us=sum(p['wall_us'] for p in probes),
                completed_worker_cpu_us=worker_cpu,completed_worker_wall_us=worker_wall,
                status='DEVELOPMENT_EVALUATION',promote=False)
