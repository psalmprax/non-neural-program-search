import os
import pytest
if not os.environ.get("CI"):  # optional dependency: skip locally, fail loudly in CI
    pytest.importorskip("cryptography", reason="needs the optional 'cryptography' package")
from test_scientia_x_evidence_trust import setup_history
from scientia_x.evidence_ledger import digest
from scientia_x.reasoning_graph import node
from scientia_x.reasoning_evidence import audit_with_ledger


def fixture():
    pub,ep,policy,event,witness,audit,transition=setup_history()
    a=policy(); es=[]
    es.append(event(es,'MODEL','s','a'*64))
    es.append(event(es,'CALIBRATION','s','b'*64,'a'*64))
    es.append(event(es,'CONSUME','s','c'*64,'b'*64,'unit'))
    def check(nodes,policies,ws,**extra):
        final=witness(es,policies[-1])
        args=dict(root_key=pub['root'],witness_key=pub['witness'],ledger_id='lab',
                  genesis_pin=digest(a),policy_pin=digest(policies[-1]),checkpoint_pin=digest(final))
        return audit_with_ledger(nodes,es,policies,ws,final,**dict(args,**extra))
    return pub,ep,policy,witness,a,es,check


def evidence(p,scope='statistical'):
    return node('evidence',dict(pin=p,scope=scope))


def test_calibration_record_binding_not_outcome_or_payload():
    pub,ep,policy,witness,a,es,check=fixture()
    nodes=[evidence(digest(es[1])),evidence('b'*64),evidence(digest(es[0])),
           evidence(digest(es[2])),evidence(digest(es[1]),'observational')]
    result=check(nodes,[a],[])
    assert [result['statuses'][n['id']] for n in nodes]==['PINNED_EVIDENCE']+['UNRESOLVED']*4
    assert result['evidence_bindings'][nodes[0]['id']]['payload_pin']=='b'*64
    assert result['scientific_validity']=='NOT_ESTABLISHED'


def test_ledger_quarantine_propagates_through_graph():
    from scientia_x.evidence_trust import key_id
    pub,ep,policy,witness,a,es,check=fixture()
    b=policy(2,digest(a),ep,[key_id(pub['model'])])
    e=evidence(digest(es[1]))
    annotation=node('annotation',dict(category='assumption',text='depends on calibration'),[e['id']])
    result=check([e,annotation],[a,b],[witness(es,a)])
    assert [result['statuses'][n['id']] for n in (e,annotation)]==['QUARANTINED']*2


def test_external_pins_cannot_be_substituted():
    pub,ep,policy,witness,a,es,check=fixture()
    n=evidence(digest(es[1]))
    with pytest.raises(ValueError,match='genesis'):
        check([n],[a],[],genesis_pin='f'*64)
    with pytest.raises(ValueError,match='pin'):
        check([n],[a],[],checkpoint_pin='f'*64)
