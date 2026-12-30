import random,json
from pathlib import Path
import pytest
import xe,voc_b64 as V,vocab
from long_superopt import actions,invert,append_suffix,suffix_frontier,_z3_prove,search_task,N
from chain_synthesis import step,solve_examples,solve
from superopt import run_prog
ROOT=Path(__file__).resolve().parents[1]
def test_default_and_long_build_short_native_parity():
    a=xe.Engine(V);b=xe.Engine(V,long_programs=True)
    for i in range(10):
        t=vocab.make_task(V,random.Random(166001+i),2+i%2)
        x=a.search(t,maxl=3,max_exec=30000);y=b.search(t,maxl=3,max_exec=30000)
        assert tuple(x[k] for k in ('prog','exec','values'))==tuple(y[k] for k in ('prog','exec','values'))
def test_multitarget_native_exact_lookup_reset_and_duplicates():
    E=xe.Engine(V,long_programs=True)
    ins=[[1],[2],[3],[5]]
    t={'sig':['I'],'ins':ins,'outs':[0,0,0,0],'out_type':'I'}
    # Same exact target with two suffix lengths: shortest suffix wins.
    r=E.search_multitarget(t,[[2,3,4,6],[2,3,4,6],[123,456,789,999]],[3,1,1],maxl=3,max_exec=1000)
    assert r['multi_hit']==1 and r['lines']==1
    assert [run_prog(r['prog'],i) for i in ins]==[2,3,4,6]
    r=E.search(dict(t,outs=[2,3,4,6]),maxl=3,max_exec=1000)
    assert r['prog']==[(N['INC'],(0,))] and 'multi_hit' not in r
def test_multitarget_domain_guard():
    E=xe.Engine(V,long_programs=True)
    t={'sig':['I'],'ins':[[1],[2]],'outs':[0,0],'out_type':'I'}
    with pytest.raises(ValueError):E.search_multitarget(t,[[1,2]],[8],maxl=3)
    with pytest.raises(ValueError):E.search_multitarget(t,[[1,2]],[1],maxl=3,model=True)
    with pytest.raises(ValueError):E.search(t,maxl=9)
def test_inverse_roundtrip_all_actions():
    rng=random.Random(166010);ins=[tuple(V.sample_inputs(rng,['I','I'])) for _ in range(64)]
    val=tuple(V._number(rng) for _ in ins)
    for a in actions(2):assert invert(a,step(a,val,ins),ins)==val
    tab,work,cap=suffix_frontier(val,ins,2,3,8)
    assert len(tab)==8 and cap
def test_independent_proof_rejects_bad_fit():
    # x and x&1 agree on 0,1, but not all 64-bit inputs.
    ref=[(N['OR'],(0,0))]
    bad=[(N['AND1'],(0,))]
    p,cex=_z3_prove(ref,bad,1,500)
    assert p=='counterexample' and run_prog(ref,cex)!=run_prog(bad,cex)
def test_frozen_length8_chain_true_minimum_and_global_proof():
    f=ROOT/'results'/'long_chain_frozen_v1.json'
    c=next(x for x in json.loads(f.read_text())['cases'] if x['id']=='chain-8-0')
    ref=[(a,tuple(b)) for a,b in c['reference']]
    s=solve(ref,2,c['seed']+20000,wall=5.,max_work=500000)
    assert s['status']=='proved' and s['minimum_chain_length']==8
    outs=[run_prog(ref,x) for x in s['samples']]
    r=solve_examples(s['samples'],outs,2,7,500000)
    assert r['status']=='no_fit_complete'
def test_live_native_inverse_suffix_task():
    f=ROOT/'results'/'long_programs_frozen_v1.json'
    c=next(x for x in json.loads(f.read_text())['cases'] if x['id']=='branch_mix-6-162672')
    ref=[(a,tuple(b)) for a,b in c['reference']]
    r=search_task(ref,2,'inverse_suffix',seed=c['seed']+50000,wall=5.,max_exec=300000,max_values=160000)
    assert r['status']=='proved' and 6<=r['lines']<=8


def test_partner_options_do_not_leak_between_engines():
    task = vocab.make_task(V, random.Random(166005), 2)
    fast = xe.Engine(V)
    fast.set_partner(True)
    fast.set_partner_projection(False)
    plain = xe.Engine(V)
    long = xe.Engine(V, long_programs=True)
    reference = long.search(task, maxl=3, max_exec=30000)
    for _ in range(2):
        hit = fast.search(task, maxl=3, max_exec=30000)
        assert hit["partner_hits"] and not hit["projection_checks"]
        actual = plain.search(task, maxl=3, max_exec=30000)
        assert not actual["partner_hits"]
        for key in ("prog", "exec", "values"):
            assert actual[key] == reference[key]
    plain.set_partner(True)
    assert plain.search(task, maxl=3, max_exec=30000)["projection_checks"] > 0
    assert fast.search(task, maxl=3, max_exec=30000)["projection_checks"] == 0
