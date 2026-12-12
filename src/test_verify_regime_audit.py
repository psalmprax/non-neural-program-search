"""Exercise the CI verifier itself on six-field records and tampered artifacts."""
from copy import deepcopy
from pathlib import Path
import runpy
import json
import pytest
from scientia_x import regime_audit as ra

verify=runpy.run_path(str(Path(__file__).resolve().parents[1]/'scripts'/'verify_regime_audit.py'))['verify']


def fixture(*,failed=False):
    p=ra.freeze('s',arm='compact',pairs=12,cap_us=500000,seed=153221,intervention='same-core-busy-helper-v1')
    sig='a'*64
    rows=[]; helper=[]
    for bit in p['order']:
        for treated in ((True,False) if bit else (False,True)):
            v=dict(status='COMPLETE',complete=True,cpu_us=100,wall_us=200 if treated else 100,signature=sig)
            if failed and treated and not any(not row[-1]['complete'] for row in rows):
                v=dict(status='LIMIT',complete=False,signature=None)
            rows.append([len(rows)+1,'s','compact',5000000,10000000,v])
            helper.append(dict(treated=treated,helper_cpu_us=int(treated)*100,helper_elapsed_us=int(treated)*200))
    account=dict(trials=24,blocked=False,
                 cpu_accounted_us=sum(v['cpu_us'] if v['complete'] else c for _,_,_,c,_,v in rows),
                 wall_accounted_us=sum(v['wall_us'] if v['complete'] else w for _,_,_,_,w,v in rows))
    return json.loads(json.dumps(dict(protocol='015C3B2B2-paired-contention-development',plan=p,records=rows,
                                     helper=helper,account=account,report=ra.audit(p,rows),reference_signature=sig)))


@pytest.mark.parametrize('failed',[False,True])
def test_verifier_accepts_six_field_records(failed):
    verify(fixture(failed=failed))


@pytest.mark.parametrize('mutation',['wall','cpu','truncated_row','signature','assignment','pvalue','loss','promotion'])
def test_verifier_rejects_bad_artifact(mutation):
    r=deepcopy(fixture())
    if mutation=='wall': r['account']['wall_accounted_us']+=1
    elif mutation=='cpu': r['account']['cpu_accounted_us']+=1
    elif mutation=='truncated_row': del r['records'][0][4]
    elif mutation=='signature': r['records'][0][-1]['signature']='bad'
    elif mutation=='assignment': r['helper'][0]['treated']=not r['helper'][0]['treated']
    elif mutation=='pvalue': r['report']['pvalue']=[1,1]
    elif mutation=='loss': r['report']['intervention_losses_us'][0]+=1
    else: r['report']['promote']=True
    with pytest.raises(AssertionError): verify(r)
