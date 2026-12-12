"""Independent verifier for the paired-contention development artifact."""
import json
import random
import sys
from fractions import Fraction as F
from itertools import product


def verify(r):
    assert r['protocol']=='015C3B2B2-paired-contention-development'
    p,rows,helper,a=(r[k] for k in ('plan','records','helper','report'))
    assert p['pairs']==12 and p['arm']=='compact' and p['seed']==153221 and p['cap_us']==500000
    assert p['alpha']==[1,20] and p['intervention']=='same-core-busy-helper-v1'
    rng=random.Random(p['seed'])
    assert p['order']==[rng.getrandbits(1) for _ in range(12)]
    assert len(rows)==len(helper)==24
    assert all(len(row)==6 for row in rows)
    assert [row[0] for row in rows]==list(range(1,25))
    assert [h['treated'] for h in helper]==[t for b in p['order'] for t in ((True,False) if b else (False,True))]
    assert all(type(h['treated']) is bool for h in helper)
    assert all(h['helper_cpu_us']>0 and h['helper_elapsed_us']>0 if h['treated'] else h['helper_cpu_us']==h['helper_elapsed_us']==0 for h in helper)
    cpu=wall=0
    losses=[]
    noncomplete=0
    for rid,scope,arm,c,w,v in rows:
        assert scope==p['scope'] and arm=='compact' and (c,w)==(5000000,10000000)
        assert isinstance(v,dict) and type(v['complete']) is bool
        assert (v['status']=='COMPLETE')==v['complete']
        if v['complete']:
            assert v['signature']==r['reference_signature']
            assert type(v['cpu_us']) is int and 0<=v['cpu_us']<=c
            assert type(v['wall_us']) is int and 0<=v['wall_us']<=w
            cpu+=v['cpu_us']; wall+=v['wall_us']
            losses.append(min(p['cap_us'],v['wall_us']))
        else:
            assert v.get('signature') is None
            cpu+=c; wall+=w
            losses.append(p['cap_us']); noncomplete+=1
    account=r['account']
    assert account['trials']==24
    assert account['cpu_accounted_us']==cpu and account['wall_accounted_us']==wall
    assert not a['promote']
    if account['blocked']:
        assert a['status']=='PROFILE_BLOCKED' and a['pvalue'] is None
    else:
        control=[v for v,h in zip(losses,helper) if not h['treated']]
        treated=[v for v,h in zip(losses,helper) if h['treated']]
        ds=[b-a for a,b in zip(control,treated)]
        prob=F(sum(sum(s*d for s,d in zip(signs,ds))>=sum(ds) for signs in product((-1,1),repeat=12)),4096)
        assert a['control_losses_us']==control and a['intervention_losses_us']==treated and a['differences_us']==ds
        assert F(*a['pvalue'])==prob and F(*a['mean_difference_us'])==F(sum(ds),12)
        assert a['noncompletions']==noncomplete
        assert a['plan_digest']==p['digest']
        assert a['status']==('INTERVENTION_DEGRADATION_SUPPORTED_IF_DESIGN_HOLDS' if prob<=F(1,20) else 'DEGRADATION_NOT_ESTABLISHED')
        print('paired control/treated mean us',sum(control)/12,sum(treated)/12,'reference p',float(prob))
    print('helper CPU us',sum(h['helper_cpu_us'] for h in helper))


if __name__=='__main__':
    with open(sys.argv[1]) as f:
        verify(json.load(f))
