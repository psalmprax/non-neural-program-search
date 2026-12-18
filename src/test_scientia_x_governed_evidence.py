from copy import deepcopy
import sqlite3
from concurrent.futures import ThreadPoolExecutor
import os
import pytest
if not os.environ.get("CI"):  # optional dependency: skip locally, fail loudly in CI
    pytest.importorskip("cryptography", reason="needs the optional 'cryptography' package")
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from scientia_x.evidence_ledger import ZERO,digest,sign_event,Journal
from scientia_x.evidence_trust import key_id,sign_policy,sign_checkpoint
from scientia_x.governed_evidence import GovernedJournal
from scientia_x.prediction_authorization import EvaluationBroker
from scientia_x.prediction_provenance import freeze_model,freeze_calibration,pin,evaluate_pinned


class Lab:
    """Constructed single-witness fixture, not an external deployed service."""
    def __init__(self,tmp_path):
        self.keys={r:Ed25519PrivateKey.generate() for r in
                   ('root','witness','model','calibration','evaluator','replacement')}
        self.pub={r:k.public_key() for r,k in self.keys.items()}
        self.epochs={r:[[1,key_id(self.pub[r])]] for r in ('model','calibration','evaluator')}
        self.policies=[self.policy(1,ZERO,self.epochs,[])]
        self.transitions=[];self.events=[]
        self.view=self.snapshot()
        self.path=tmp_path/'governed.db'
        self.journal=self.open()

    def policy(self,v,previous,epochs,revoked):
        return sign_policy(self.keys['root'],ledger_id='lab',version=v,previous=previous,
                           epochs=deepcopy(epochs),revoked=sorted(revoked))

    def open(self):
        return GovernedJournal(self.path,ledger_id='lab',root_key=self.pub['root'],
                               witness_key=self.pub['witness'],genesis_pin=digest(self.policies[0]),
                               current_view=lambda:self.view,publish_tip=self.publish)

    def publish(self,record,receipt):
        assert receipt['checkpoint']==(len(self.events)+1,digest(record))
        self.events.append(record);self.view=self.snapshot()

    def tip(self):
        return len(self.events),digest(self.events[-1]) if self.events else ZERO

    def snapshot(self):
        pp=digest(self.policies[-1]);seq,head=self.tip()
        w=sign_checkpoint(self.keys['witness'],ledger_id='lab',policy_pin=pp,sequence=seq,head=head)
        return dict(policies=deepcopy(self.policies),transition_witnesses=deepcopy(self.transitions),
                    checkpoint=w,policy_pin=pp,checkpoint_pin=digest(w))

    def event(self,kind,study,p,parent=ZERO,unit=None,role=None):
        seq,head=self.tip()
        role=role or dict(MODEL='model',CALIBRATION='calibration',CONSUME='evaluator')[kind]
        return sign_event(self.keys[role],ledger_id='lab',seq=seq+1,previous=head,
                          kind=kind,study=study,pin=p,parent=parent,unit=unit)

    def accept(self,event):
        result=self.journal.append(event,checkpoint=self.tip())
        self.events.append(event);self.view=self.snapshot()
        assert result['checkpoint']==self.tip()
        return result

    def update(self,rotate=None,revoke=()):
        old=self.policies[-1]
        self.transitions.append(self.snapshot()['checkpoint'])
        epochs=deepcopy(old['body']['epochs'])
        if rotate:
            epochs[rotate].append([len(self.events)+1,key_id(self.pub['replacement'])])
        revoked=set(old['body']['revoked'])|{key_id(self.pub[r]) for r in revoke}
        self.policies.append(self.policy(len(self.policies)+1,digest(old),epochs,revoked))
        self.view=self.snapshot()

    def base(self):
        self.accept(self.event('MODEL','s','a'*64))
        self.accept(self.event('CALIBRATION','s','b'*64,'a'*64))


def test_live_rotation_and_revoked_dependency(tmp_path):
    lab=Lab(tmp_path);lab.base()
    lab.update(rotate='model',revoke=['model'])
    with pytest.raises(ValueError,match='signature'):
        lab.journal.append(lab.event('MODEL','new','d'*64),checkpoint=lab.tip())
    with pytest.raises(ValueError,match='quarantined'):
        lab.journal.append(lab.event('CONSUME','s','c'*64,'b'*64,'unit:1'),checkpoint=lab.tip())
    lab.accept(lab.event('MODEL','new','d'*64,role='replacement'))
    lab.accept(lab.event('CALIBRATION','new','e'*64,'d'*64))
    lab.accept(lab.event('CONSUME','new','f'*64,'e'*64,'unit:2'))
    assert lab.journal.inspect()['consumed']==['unit:2']


def test_revoked_active_key_and_policy_floor_survive_denial(tmp_path):
    lab=Lab(tmp_path);lab.base()
    stale=deepcopy(lab.view)
    lab.update(revoke=['evaluator'])
    current=deepcopy(lab.view)
    record=lab.event('CONSUME','s','c'*64,'b'*64,'unit:1')
    with pytest.raises(ValueError,match='signer revoked'):
        lab.journal.append(record,checkpoint=lab.tip())
    lab.view=stale
    with pytest.raises(ValueError,match='policy rollback'):
        lab.open().append(record,checkpoint=lab.tip())
    lab.view=current
    assert lab.open().inspect()['consumed']==[]


def test_new_witness_required_after_every_append(tmp_path):
    lab=Lab(tmp_path)
    event=lab.event('MODEL','s','a'*64)
    result=lab.journal.append(event,checkpoint=lab.tip())
    lab.events.append(event)
    assert not result['witnessed']
    with pytest.raises(ValueError,match='length'):
        lab.journal.inspect()
    lab.view=lab.snapshot()
    assert lab.journal.inspect()['checkpoint']==lab.tip()


def test_consumption_survives_revocation_and_rotation(tmp_path):
    lab=Lab(tmp_path);lab.base()
    lab.accept(lab.event('CONSUME','s','c'*64,'b'*64,'unit:1'))
    lab.update(rotate='evaluator',revoke=['evaluator'])
    lab.journal.inspect()
    with pytest.raises(ValueError,match='already consumed'):
        lab.journal.append(lab.event('CONSUME','s','d'*64,'b'*64,'unit:1',role='replacement'),
                           checkpoint=lab.tip())
    assert lab.journal.inspect()['consumed']==['unit:1']


def test_legacy_database_not_silently_adopted(tmp_path):
    lab=Lab(tmp_path)
    old=tmp_path/'old.db'
    Journal(old,ledger_id='lab',keys={r:lab.pub[r] for r in lab.epochs})
    lab.path=old
    with pytest.raises(ValueError,match='migration'):
        lab.open()


def test_rollback_and_wrong_genesis(tmp_path):
    lab=Lab(tmp_path);lab.base();lab.journal.inspect()
    with sqlite3.connect(lab.path) as db:
        db.execute('DELETE FROM events WHERE seq=2')
    with pytest.raises(ValueError,match='rollback'):
        lab.open().inspect()
    with pytest.raises(ValueError,match='mismatched'):
        GovernedJournal(lab.path,ledger_id='lab',root_key=lab.pub['root'],
                        witness_key=lab.pub['witness'],genesis_pin='f'*64,current_view=lambda:lab.view)


def test_governed_real_predictor_broker_and_concurrent_release(tmp_path):
    lab=Lab(tmp_path)
    model=freeze_model(['train:1'],dimension=2,degree=1,coefficients=[0]*3,alpha_power=2)
    mp=pin(model)
    cal=freeze_calibration(model,model_pin=mp,calibration_ids=[f'cal:{i}' for i in range(8)],
                           calibration=[(0,0,i%3) for i in range(8)])
    cp=pin(cal)
    lab.accept(lab.event('MODEL','s',mp));lab.accept(lab.event('CALIBRATION','s',cp,mp))
    kw=dict(model=model,calibration_manifest=cal,queries=[(0,0)],
            model_pin=mp,calibration_pin=cp,query_ids=['audit:1'])
    qp=evaluate_pinned(model,cal,[(0,0)],model_pin=mp,calibration_pin=cp,
                       query_ids=['audit:1'])['provenance']['query_pin']
    record=lab.event('CONSUME','s',qp,cp,'audit:1')
    tip=lab.tip();calls=[]
    def load(unit,query_pin):
        with sqlite3.connect(lab.path) as db:
            assert db.execute('SELECT COUNT(*) FROM events').fetchone()[0]==3
        assert query_pin==qp
        calls.append(unit);return [0]
    brokers=[EvaluationBroker(lab.open(),load_labels=load) for _ in range(2)]
    def attempt(i):
        try:
            return brokers[i%2].evaluate(record,checkpoint=tip,**kw)['status']
        except ValueError:
            return 'DENIED'
    with ThreadPoolExecutor(max_workers=4) as pool:
        results=list(pool.map(attempt,range(8)))
    assert results.count('EVALUATED')==1 and calls==['audit:1']
    assert lab.journal.inspect()['consumed']==['audit:1']


def test_broker_revoked_evaluator_never_reads(tmp_path):
    lab=Lab(tmp_path)
    model=freeze_model(['train:1'],dimension=2,degree=1,coefficients=[0]*3,alpha_power=2)
    mp=pin(model)
    cal=freeze_calibration(model,model_pin=mp,calibration_ids=[f'cal:{i}' for i in range(8)],
                           calibration=[(0,0,0)]*8)
    cp=pin(cal)
    lab.accept(lab.event('MODEL','s',mp));lab.accept(lab.event('CALIBRATION','s',cp,mp))
    qp=evaluate_pinned(model,cal,[(0,0)],model_pin=mp,calibration_pin=cp,
                       query_ids=['audit:1'])['provenance']['query_pin']
    record=lab.event('CONSUME','s',qp,cp,'audit:1')
    lab.update(revoke=['evaluator'])
    broker=EvaluationBroker(lab.journal,load_labels=lambda *_:pytest.fail('revoked key accessed labels'))
    with pytest.raises(ValueError,match='revoked'):
        broker.evaluate(record,checkpoint=lab.tip(),model=model,calibration_manifest=cal,queries=[(0,0)],
                        model_pin=mp,calibration_pin=cp,query_ids=['audit:1'])
    assert lab.journal.inspect()['consumed']==[]


def test_missing_post_commit_witness_burns_without_release(tmp_path):
    lab=Lab(tmp_path);lab.base()
    record=lab.event('CONSUME','s','c'*64,'b'*64,'unit:1')
    journal=GovernedJournal(lab.path,ledger_id='lab',root_key=lab.pub['root'],
                            witness_key=lab.pub['witness'],genesis_pin=digest(lab.policies[0]),
                            current_view=lambda:lab.view)
    receipt=journal.append(record,checkpoint=lab.tip())
    with pytest.raises(ValueError,match='publisher unavailable'):
        journal.confirm_release(record,receipt)
    lab.events.append(record);lab.view=lab.snapshot()
    assert lab.journal.inspect()['consumed']==['unit:1']


def test_revocation_between_commit_and_witness_quarantines_release(tmp_path):
    lab=Lab(tmp_path);lab.base()
    record=lab.event('CONSUME','s','c'*64,'b'*64,'unit:1')
    def publish(event,receipt):
        lab.publish(event,receipt)
        lab.update(revoke=['evaluator'])
    journal=GovernedJournal(lab.path,ledger_id='lab',root_key=lab.pub['root'],
                            witness_key=lab.pub['witness'],genesis_pin=digest(lab.policies[0]),
                            current_view=lambda:lab.view,publish_tip=publish)
    receipt=journal.append(record,checkpoint=lab.tip())
    with pytest.raises(ValueError,match='release quarantined'):
        journal.confirm_release(record,receipt)
    assert journal.inspect()['consumed']==['unit:1']


def test_unwitnessed_local_tip_cannot_be_deleted_to_reuse_unit(tmp_path):
    lab=Lab(tmp_path);lab.base()
    record=lab.event('CONSUME','s','c'*64,'b'*64,'unit:1')
    lab.journal.append(record,checkpoint=lab.tip())
    with sqlite3.connect(lab.path) as db:
        db.execute('DELETE FROM events WHERE seq=3')
    with pytest.raises(ValueError,match='rollback'):
        lab.open().append(record,checkpoint=lab.tip())

def test_shared_release_authority_across_independent_journals(tmp_path):
    from scientia_x.release_authority import ReleaseAuthority
    gates=[tmp_path/'a',tmp_path/'b']
    for path in gates: path.mkdir()
    labs=[Lab(path) for path in gates]
    gate=ReleaseAuthority(tmp_path/'release.db',domain='shared-audit')
    model=freeze_model(['train:1'],dimension=2,degree=1,coefficients=[0]*3,alpha_power=2)
    mp=pin(model)
    cal=freeze_calibration(model,model_pin=mp,calibration_ids=[f'cal:{i}' for i in range(8)],
                           calibration=[(0,0,0)]*8)
    cp=pin(cal)
    qp=evaluate_pinned(model,cal,[(0,0)],model_pin=mp,calibration_pin=cp,
                       query_ids=['audit:1'])['provenance']['query_pin']
    reads=[]
    def load(unit,query_pin):
        reads.append(unit);return [0]
    results=[]
    for lab in labs:
        lab.accept(lab.event('MODEL','s',mp));lab.accept(lab.event('CALIBRATION','s',cp,mp))
        record=lab.event('CONSUME','s',qp,cp,'audit:1')
        broker=EvaluationBroker(lab.journal,load_labels=load,release_authority=gate)
        results.append(broker.evaluate(record,checkpoint=lab.tip(),model=model,
                      calibration_manifest=cal,queries=[(0,0)],model_pin=mp,
                      calibration_pin=cp,query_ids=['audit:1'])['status'])
    assert results==['EVALUATED','EVALUATION_FAILED_CONSUMED']
    assert reads==['audit:1'] and gate.reserved('audit:1')
