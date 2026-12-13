"""Independent artifact check for the fixed-work diagnostic development study."""
import hashlib
import json
import random
import sys
from fractions import Fraction as F


def digest(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def verify(r):
    assert r['protocol']=='015C3B2B3A-fixed-work-probe-development'
    pairs=[]
    for key,seed in (('train',153231),('test',153232)):
        a=r[key]; rng=random.Random(seed)
        assert a['order']==[rng.getrandbits(1) for _ in range(8)]
        rows,probes,helper=a['records'],a['probes'],a['helper']
        assert len(rows)==len(probes)==len(helper)==16
        assert [h['treated'] for h in helper]==[t for b in a['order'] for t in ((True,False) if b else (False,True))]
        assert all(h['helper_cpu_us']>0 and h['helper_elapsed_us']>0 if h['treated'] else h['helper_cpu_us']==h['helper_elapsed_us']==0 for h in helper)
        labels=[]; cpu=wall=0
        for i,(row,p) in enumerate(zip(rows,probes),1):
            rid,scope,arm,c,w,v=row
            assert rid==i==p['trial_id'] and scope==a['scope'] and arm=='compact' and (c,w)==(5000000,10000000)
            assert p['checksum']==360220017 and p['cpu_us']>0 and p['wall_us']>0
            assert type(v['complete']) is bool and (v['status']=='COMPLETE')==v['complete']
            if v['complete']:
                assert v['signature']==a['signature'] and 0<v['cpu_us']<=c and 0<v['wall_us']<=w
                cpu+=v['cpu_us']; wall+=v['wall_us']
            else:
                assert v.get('signature') is None
                cpu+=c; wall+=w
            labels.append((int(2*p['wall_us']>=3*p['cpu_us']),int(not v['complete'] or 2*v['wall_us']>=3*v['cpu_us'])))
        assert a['account']['trials']==16 and not a['account']['blocked']
        assert a['account']['cpu_accounted_us']==cpu and a['account']['wall_accounted_us']==wall
        pairs.append(labels)
    t,e=pairs; m=r['model']; a=r['result']; train,test=r['train'],r['test']
    assert m['scope']==train['scope']!=test['scope'] and m['n']==16
    assert m['digest']==digest({k:v for k,v in m.items() if k!='digest'})
    assert m['evidence']==digest((train['records'],train['probes']))
    base=F(1+sum(y for _,y in t),18)
    assert F(*m['baseline'])==base
    for x in (0,1):
        ys=[y for f,y in t if f==x]
        assert m['counts'][x]==len(ys)
        assert F(*m['conditional'][x])==(F(1+sum(ys),2+len(ys)) if ys else base)
    assert a['n']==16 and a['adverse']==sum(y for _,y in e) and a['features']==sum(x for x,_ in e)
    assert F(*a['brier_probe'])==sum((F(*m['conditional'][x])-y)**2 for x,y in e)/16
    assert F(*a['brier_baseline'])==sum((base-y)**2 for _,y in e)/16
    assert a['noncompletions']==sum(not row[-1]['complete'] for row in test['records'])
    for key in ('cpu_us','wall_us'):
        assert a['probe_'+key]==sum(p[key] for p in test['probes'])
        assert a['completed_worker_'+key]==sum(row[-1][key] for row in test['records'] if row[-1]['complete'])
    assert a['status']=='DEVELOPMENT_EVALUATION' and not a['promote']
    print('probe and baseline Brier',a['brier_probe'],a['brier_baseline'],'probe CPU us',a['probe_cpu_us'],'completed worker CPU us',a['completed_worker_cpu_us'])


if __name__=='__main__':
    with open(sys.argv[1]) as f: verify(json.load(f))
