from concurrent.futures import ThreadPoolExecutor
import copy
import sqlite3
import os
import pytest
if not os.environ.get("CI"):  # optional dependency: skip locally, fail loudly in CI
    pytest.importorskip("cryptography", reason="needs the optional 'cryptography' package")
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from scientia_x import evidence_ledger as ledger
from scientia_x.evidence_ledger import Journal, IncrementalJournal, ZERO, sign_event
from scientia_x.prediction_provenance import freeze_model, freeze_calibration, pin, evaluate_pinned
from scientia_x.prediction_authorization import EvaluationBroker


def fixture(tmp_path, mode='point', count=8):
    secret = {r: Ed25519PrivateKey.generate() for r in ledger.ROLES.values()}
    keys = {r: k.public_key() for r, k in secret.items()}
    j = IncrementalJournal(tmp_path/'journal.db', ledger_id='lab', keys=keys)
    model = freeze_model(['train:1'], dimension=2, degree=1, coefficients=[0]*3,
                         alpha_power=2, mode=mode, batch_size=1 if mode=='point' else 2)
    rows = [(0, 0, i % 3) for i in range(count)]
    if mode=='batch':
        rows = [[r, (0, 0, 3)] for r in rows]
    mp = pin(model)
    cal = freeze_calibration(model, model_pin=mp,
                             calibration_ids=[f'cal:{i}' for i in range(count)], calibration=rows)
    cp = pin(cal)
    queries = [(0, 0)] if mode=='point' else [(0, 0), (0, 0)]
    kw = dict(model=model, calibration_manifest=cal, queries=queries,
              model_pin=mp, calibration_pin=cp, query_ids=['audit:1'])
    def event(kind, checkpoint, p, parent=ZERO, unit=None, study='study', role=None):
        return sign_event(secret[role or ledger.ROLES[kind]], ledger_id='lab',
                          seq=checkpoint[0]+1, previous=checkpoint[1], kind=kind,
                          study=study, pin=p, parent=parent, unit=unit)
    m = event('MODEL', (0,ZERO), mp)
    tip = j.append(m, checkpoint=(0,ZERO))['checkpoint']
    c = event('CALIBRATION',tip,cp,mp)
    tip = j.append(c, checkpoint=tip)['checkpoint']
    # Unlabeled queries only, using the actual repository predictor.
    qp = evaluate_pinned(model, cal, queries, model_pin=mp, calibration_pin=cp,
                         query_ids=['audit:1'])['provenance']['query_pin']
    return j, keys, event, m, c, tip, kw, event('CONSUME',tip,qp,cp,'audit:1')


@pytest.mark.parametrize('mode,labels,covered',[('point',[1],1),('batch',[1,4],1)])
def test_actual_predictor_and_release_order(tmp_path, mode, labels, covered):
    j, keys, e, m, c, tip, kw, record = fixture(tmp_path,mode)
    calls = []
    with j:
        def load(unit, query_pin):
            # Independently inspect committed storage before reading any labels.
            assert unit in Journal(j.path,ledger_id='lab',keys=keys).inspect()['consumed']
            assert query_pin == record['body']['pin']
            calls.append(unit)
            return labels
        broker = EvaluationBroker(j,load_labels=load)
        with pytest.raises(ValueError):
            broker.evaluate(record,checkpoint=tip,**dict(kw,queries=[(1,0)]*len(kw['queries'])))
        bad = copy.deepcopy(record); bad['signature']='0'*128
        with pytest.raises(ValueError,match='signature'):
            broker.evaluate(bad,checkpoint=tip,**kw)
        assert not calls and j.inspect()['checkpoint']==tip
        result = broker.evaluate(record,checkpoint=tip,**kw)
        assert result['covered']==covered and result['rows']==len(labels)
        assert 'labels' not in result and calls==['audit:1']
        with pytest.raises(ValueError):
            broker.evaluate(record,checkpoint=tip,**kw)
        assert calls==['audit:1']


def test_unresolved_does_not_read_or_consume(tmp_path):
    j, keys, e, m, c, tip, kw, record = fixture(tmp_path,count=2)
    with j:
        broker = EvaluationBroker(j,load_labels=lambda *_: pytest.fail('read before authorization'))
        with pytest.raises(ValueError,match='unresolved'):
            broker.evaluate(record,checkpoint=tip,**kw)
        assert j.inspect()['checkpoint']==tip


def test_loader_failure_burns_authorization(tmp_path):
    j, keys, e, m, c, tip, kw, record = fixture(tmp_path)
    with j:
        calls=[]
        def load(*_):
            calls.append(1)
            raise RuntimeError('protected store unavailable')
        broker=EvaluationBroker(j,load_labels=load)
        result=broker.evaluate(record,checkpoint=tip,**kw)
        assert result['status']=='EVALUATION_FAILED_CONSUMED'
        assert set(result)=={'status','checkpoint','query_pin','unit'}
        new=j.inspect()['checkpoint']
        assert j.inspect()['consumed']=={'audit:1'}
        retry=e('CONSUME',new,record['body']['pin'],kw['calibration_pin'],'audit:1')
        with pytest.raises(ValueError,match='already consumed'):
            broker.evaluate(retry,checkpoint=new,**kw)
        assert calls==[1]


def test_concurrent_brokers_one_read(tmp_path):
    j, keys, e, m, c, tip, kw, record = fixture(tmp_path)
    with j, IncrementalJournal(j.path,ledger_id='lab',keys=keys) as other:
        calls=[]
        def load(*_):
            calls.append(1)
            return [0]
        brokers=[EvaluationBroker(x,load_labels=load) for x in (j,other)]
        def attempt(i):
            try:
                brokers[i%2].evaluate(record,checkpoint=tip,**kw)
                return True
            except ValueError:
                return False
        with ThreadPoolExecutor(max_workers=8) as pool:
            assert sum(pool.map(attempt,range(16)))==1
        assert calls==[1]


def test_incremental_replay_equivalence_and_external_tamper(tmp_path,monkeypatch):
    j,keys,e,m,c,tip,kw,record=fixture(tmp_path)
    with j:
        calls=[]
        original=ledger._apply
        def counted(*a,**k):
            calls.append(1)
            return original(*a,**k)
        monkeypatch.setattr(ledger,'_apply',counted)
        for i in range(10):
            tip=j.append(e('CONSUME',tip,'c'*64,kw['calibration_pin'],f'unit:{i}'),
                         checkpoint=tip)['checkpoint']
        assert len(calls)==10
        assert j.inspect(checkpoint=tip)==Journal(j.path,ledger_id='lab',keys=keys).inspect(checkpoint=tip)
        m['body']['pin']='f'*64
        with sqlite3.connect(j.path) as db:
            db.execute('UPDATE events SET record=? WHERE seq=1',(ledger.canonical(m).decode(),))
        with pytest.raises(ValueError,match='signature'):
            j.append(e('CONSUME',tip,'c'*64,kw['calibration_pin'],'unit:new'),checkpoint=tip)


def test_wrong_role_and_rollback(tmp_path):
    j,keys,e,m,c,tip,kw,record=fixture(tmp_path)
    with j:
        bad=e('CONSUME',tip,record['body']['pin'],kw['calibration_pin'],'audit:1',role='model')
        with pytest.raises(ValueError,match='signature'):
            j.append(bad,checkpoint=tip)
        with sqlite3.connect(j.path) as db:
            db.execute('DELETE FROM events WHERE seq=2')
        with pytest.raises(ValueError,match='checkpoint'):
            j.inspect(checkpoint=tip)


def test_restart_stale_checkpoint_and_global_unit_reuse(tmp_path):
    j,keys,e,m,c,tip,kw,record=fixture(tmp_path)
    with j:
        new=j.append(record,checkpoint=tip)['checkpoint']
    with IncrementalJournal(j.path,ledger_id='lab',keys=keys) as reopened:
        assert reopened.inspect(checkpoint=new)['consumed']=={'audit:1'}
        with pytest.raises(ValueError,match='stale'):
            reopened.append(record,checkpoint=tip)
        new=reopened.append(e('MODEL',new,'d'*64,study='other'),checkpoint=new)['checkpoint']
        new=reopened.append(e('CALIBRATION',new,'e'*64,'d'*64,study='other'),checkpoint=new)['checkpoint']
        with pytest.raises(ValueError,match='already consumed'):
            reopened.append(e('CONSUME',new,'f'*64,'e'*64,'audit:1',study='other'),checkpoint=new)
        assert reopened.inspect()['checkpoint']==new


def test_database_schema_and_write_failure_invalidate_cache(tmp_path):
    j,keys,e,m,c,tip,kw,record=fixture(tmp_path)
    with j:
        with sqlite3.connect(j.path) as db:
            db.execute("CREATE TRIGGER reject_insert BEFORE INSERT ON events BEGIN SELECT RAISE(ABORT, 'test'); END")
        with pytest.raises(ValueError,match='schema'):
            j.append(record,checkpoint=tip)
        with sqlite3.connect(j.path) as db:
            db.execute('DROP TRIGGER reject_insert')
        def deny(action,name,*_):
            return sqlite3.SQLITE_DENY if action==sqlite3.SQLITE_INSERT and name=='events' else sqlite3.SQLITE_OK
        j._db.set_authorizer(deny)
        with pytest.raises(sqlite3.DatabaseError):
            j.append(record,checkpoint=tip)
        j._db.set_authorizer(None)
        assert j.inspect()['checkpoint']==tip
        assert j.append(record,checkpoint=tip)['consumed']=={'audit:1'}


def test_wrong_model_dependency_never_loads(tmp_path):
    j,keys,e,m,c,tip,kw,record=fixture(tmp_path)
    with j:
        new=j.append(e('MODEL',tip,'d'*64,study='wrong'),checkpoint=tip)['checkpoint']
        new=j.append(e('CALIBRATION',new,kw['calibration_pin'],'d'*64,study='wrong'),checkpoint=new)['checkpoint']
        signed=e('CONSUME',new,record['body']['pin'],kw['calibration_pin'],'audit:1',study='wrong')
        broker=EvaluationBroker(j,load_labels=lambda *_:pytest.fail('invalid dependency reached loader'))
        with pytest.raises(ValueError,match='model dependency'):
            broker.evaluate(signed,checkpoint=new,**kw)
        assert j.inspect()['checkpoint']==new


def test_invalid_label_response_burns_without_disclosing_labels(tmp_path):
    j,keys,e,m,c,tip,kw,record=fixture(tmp_path)
    with j:
        broker=EvaluationBroker(j,load_labels=lambda *_:['protected malformed response'])
        result=broker.evaluate(record,checkpoint=tip,**kw)
        assert result['status']=='EVALUATION_FAILED_CONSUMED'
        assert 'protected' not in str(result)
        assert j.inspect()['consumed']=={'audit:1'}
