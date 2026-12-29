"""Regression/audit for opt-in recursive optimization of frozen B64 corpus."""
from pathlib import Path
import gzip
import json
import sys
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import recursive_b64_improvement as opt
from replay_independent_bv import sha_program
from scientia_x.independent_bv_verify import integer_eval, validate


def test_last_register_and_dead_node_semantics():
    p=((2,(0,)),(0,(1,)),(3,(2,)),(21,(4,4)))
    # NOT(input1) is dead, while input0 must remain distinguishable from input1.
    compiled=opt.compile_graph(opt.graph(p,2)[-1],2)
    assert len(compiled)<len(p)
    for v in opt.vectors(2,8842,32):
        assert integer_eval(p,v)==integer_eval(compiled,v)
    assert opt.compile_graph(0,2)==((21,(0,0)),)
    assert opt.compile_graph(1,2)==()


def test_repeated_rewrite_and_exact_independent_control():
    pytest.importorskip('bitwuzla')
    pytest.importorskip('cvc5')
    p=((0,(0,)),(0,(1,)),(2,(2,)),(3,(3,)))
    r=opt.reduce_program((),p,1)
    assert r['final_metric']==0
    assert r['rounds'][-1]['strict_neighbours']==0
    for rd in r['rounds']:
        for a in rd['attempts']:
            if a['decision']=='accepted':
                assert opt.all_status(a['incumbent_checks'],'unsat')
                assert opt.all_status(a['reference_checks'],'unsat')
                assert opt.all_status(a['negative_control'],'sat')


def test_unknown_fails_closed(monkeypatch):
    monkeypatch.setattr(opt,'checks',lambda *args:{name:{'status':'unknown','counterexample':None}
                                                   for name in opt.BACKENDS})
    p=((0,(0,)),(0,(1,)))
    result=opt.reduce_program((),p,1)
    assert result['final_program']==p
    assert any(a['decision']=='not_independently_proved' for a in result['rounds'][0]['attempts'])


def test_receipt_replays_archived_baseline_and_all_conflicts():
    pytest.importorskip('bitwuzla')
    pytest.importorskip('cvc5')
    r=json.loads(gzip.decompress((opt.ROOT/'docs/evidence/recursive-b64-r29/receipt.json.gz').read_bytes()))
    groups,hashes,_,r28=opt.frozen_panel(opt.ROOT)
    assert r['source_hashes']==hashes and r['r28_incumbent_sha256']==r28
    lookup={(n,sha_program(ref),sha_program(orig)): (ref,initial,occ)
            for (n,ref,orig,initial),occ in groups.items()}
    for row in r['evidence']:
        n=row['nin']
        ref,current,occ=lookup.pop((n,row['reference_sha256'],row['original_sha256']))
        assert list(map(list,occ))==row['occurrences']
        assert sha_program(current)==row['initial_sha256']
        for rd in row['rounds']:
            assert sha_program(current)==rd['before_sha256'] and len(current)==rd['before_metric']
            for a in rd['attempts']:
                q=validate(a['candidate'],n)
                assert len(q)<len(current) and sha_program(q)==a['sha256']
                if a['decision']=='heldout_reject':
                    assert integer_eval(current,a['counterexample'])!=integer_eval(q,a['counterexample'])
                elif a['decision']=='accepted':
                    # Independent rerun, not reliance on receipt labels.
                    assert opt.all_status(opt.checks(current,q,n,3000),'unsat')
                    assert opt.all_status(opt.checks(ref,q,n,3000),'unsat')
                    wrong=q+((0,(n+len(q)-1,)),)
                    assert opt.all_status(opt.checks(ref,wrong,n,3000),'sat')
                    current=q
            assert sha_program(current)==rd['after_sha256'] and len(current)==rd['after_metric']
        assert row['final_sha256']==sha_program(current)
        assert row['final_metric']==len(current)
        # Re-enumerate the declared final frontier and ensure every strict proposal
        # was rejected, including timeout/unknown (never silently admitted).
        assert rd['strict_neighbours']==len(opt.neighbours(current,n))
        assert len(rd['attempts'])==rd['strict_neighbours']
        assert all(a['decision']!='accepted' for a in rd['attempts'])
    assert not lookup
    assert r['summary']['occurrences']==280
