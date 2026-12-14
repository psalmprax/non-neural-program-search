"""Opt-in policy-aware journal with a durable local trust floor.

Requires a trusted, current view provider and independently witnessed exact
tips. One authoritative SQLite file only; not a distributed release service.
"""
from contextlib import closing
from copy import deepcopy
import sqlite3
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from .evidence_ledger import ZERO, ROLES, MAX_EVENTS, Journal, canonical, digest, _id, _hex, _empty, _apply
from .evidence_trust import audit_policy_chain, key_id

_EVENTS = 'CREATE TABLE events(seq INTEGER PRIMARY KEY, record TEXT NOT NULL)'
_FLOOR = ('CREATE TABLE trust_floor(id INTEGER PRIMARY KEY CHECK(id=1), ledger TEXT NOT NULL, '
          'genesis TEXT NOT NULL, root TEXT NOT NULL, witness TEXT NOT NULL, '
          'version INTEGER NOT NULL, policy TEXT NOT NULL, seq INTEGER NOT NULL, head TEXT NOT NULL)')


class GovernedJournal:
    """Full policy audit before each append; deliberately not an incremental fast path.

    current_view is provisioned by trusted service code, not by the request.
    It returns signed policies, transition witnesses, exact checkpoint, and
    independently retained policy_pin/checkpoint_pin. It must not re-enter
    the journal. Missing/stale witness or policy rollback fails closed.
    """
    def __init__(self, path, *, ledger_id, root_key, witness_key, genesis_pin, current_view, publish_tip=None):
        if (not _id(ledger_id) or not _hex(genesis_pin)
                or not isinstance(root_key, Ed25519PublicKey)
                or not isinstance(witness_key, Ed25519PublicKey)
                or key_id(root_key)==key_id(witness_key) or not callable(current_view)
                or (publish_tip is not None and not callable(publish_tip))):
            raise ValueError('invalid governed trust configuration')
        self.path, self.ledger_id = str(path), ledger_id
        self._root, self._witness = root_key, witness_key
        self._genesis, self._current_view = genesis_pin, current_view
        self._publish_tip = publish_tip
        with closing(self._connect()) as db:
            db.execute('BEGIN IMMEDIATE')
            try:
                schema=self._schema_rows(db)
                if not schema:
                    db.execute(_EVENTS); db.execute(_FLOOR)
                    db.execute('INSERT INTO trust_floor VALUES (1,?,?,?,?,?,?,?,?)',
                               (*self._identity(),1,self._genesis,0,ZERO))
                self._floor(db)
                db.commit()
            except BaseException:
                db.rollback()
                raise

    def _identity(self):
        return self.ledger_id,self._genesis,key_id(self._root),key_id(self._witness)

    def _connect(self):
        return sqlite3.connect(self.path,timeout=5,isolation_level=None)

    @staticmethod
    def _schema_rows(db):
        return db.execute('SELECT type,name,sql FROM main.sqlite_master ORDER BY type,name LIMIT 3').fetchall()

    def _floor(self,db):
        if self._schema_rows(db)!=[('table','events',_EVENTS),('table','trust_floor',_FLOOR)]:
            raise ValueError('unexpected governed journal schema; explicit migration required')
        rows=db.execute('SELECT * FROM trust_floor LIMIT 2').fetchall()
        if len(rows)!=1 or rows[0][:5]!=(1,*self._identity()):
            raise ValueError('missing or mismatched trust floor')
        version,pin,seq,head=rows[0][5:]
        if (type(version) is not int or not 1<=version<=128 or not _hex(pin)
                or type(seq) is not int or not 0<=seq<=MAX_EVENTS or not _hex(head)
                or (seq==0)!=(head==ZERO)):
            raise ValueError('invalid trust floor')
        return version,pin,seq,head

    def _observe(self,db):
        version,old_pin,old_seq,old_head=self._floor(db)
        events=Journal._read(self,db)
        view=deepcopy(self._current_view())
        fields={'policies','transition_witnesses','checkpoint','policy_pin','checkpoint_pin'}
        if type(view) is not dict or set(view)!=fields:
            raise ValueError('invalid external trust view')
        policies=view['policies']
        if not isinstance(policies,(tuple,list)) or not 1<=len(policies)<=128:
            raise ValueError('invalid external policy chain')
        if digest(policies[0])!=self._genesis:
            raise ValueError('genesis pin mismatch')
        if len(policies)<version or digest(policies[version-1])!=old_pin:
            raise ValueError('policy rollback or fork')
        if len(events)<old_seq or (old_seq and digest(events[old_seq-1])!=old_head):
            raise ValueError('local history rollback or fork')
        audit=audit_policy_chain(events,policies,view['transition_witnesses'],view['checkpoint'],
                                 root_key=self._root,witness_key=self._witness,ledger_id=self.ledger_id,
                                 policy_pin=view['policy_pin'],checkpoint_pin=view['checkpoint_pin'])
        seq,head=audit['checkpoint']
        db.execute('UPDATE trust_floor SET version=?,policy=?,seq=?,head=? WHERE id=1',
                   (len(policies),audit['policy_pin'],seq,head))
        return audit,policies[-1]['body']

    def inspect(self, *, checkpoint=None):
        """Audit the currently witnessed tip and persist the accepted trust floor."""
        with closing(self._connect()) as db:
            db.execute('BEGIN IMMEDIATE')
            try:
                audit,_=self._observe(db)
                db.commit()
            except BaseException:
                db.rollback()
                raise
        if checkpoint is not None and tuple(checkpoint)!=audit['checkpoint']:
            raise ValueError('stale checkpoint')
        return audit

    @staticmethod
    def _validate_next(audit,policy,record,checkpoint,expected_model_pin,ledger_id):
        tip=audit['checkpoint']
        if (not isinstance(checkpoint,(list,tuple)) or len(checkpoint)!=2
                or type(checkpoint[0]) is not int or not _hex(checkpoint[1])
                or tuple(checkpoint)!=tip):
            raise ValueError('stale or absent append checkpoint')
        body=record.get('body') if type(record) is dict else None
        if (type(body) is not dict or type(body.get('kind')) is not str
                or body['kind'] not in ROLES or not _id(body.get('study'))):
            raise ValueError('invalid event')
        kind,study=body['kind'],body['study']
        state=_empty()
        state.update(seq=tip[0],previous=tip[1],consumed=set(audit['consumed']))
        model_records,cal_records={},{}
        for r in audit['records']:
            if r['kind']=='MODEL':
                model_records[r['study']]=r
                state['models'][r['study']]=r['pin']
            elif r['kind']=='CALIBRATION':
                cal_records[r['study']]=r
                state['calibrations'][r['study']]=r['pin']
        active={r:next(k for s,k in reversed(es) if s<=tip[0]+1)
                for r,es in policy['epochs'].items()}
        if active[ROLES[kind]] in policy['revoked']:
            raise ValueError('active signer revoked')
        # The ledger validates the signature, sequence, study dependency and
        # permanent global consumption set using the current active keys.
        keys={r:Ed25519PublicKey.from_public_bytes(bytes.fromhex(k)) for r,k in active.items()}
        _apply(state,record,ledger_id,keys)
        deps=[] if kind=='MODEL' else [model_records[study]] if kind=='CALIBRATION' else [cal_records[study],model_records[study]]
        if any(r['status']=='QUARANTINED' for r in deps):
            raise ValueError('quarantined dependency')
        if expected_model_pin is not None and (kind!='CONSUME' or not _hex(expected_model_pin)
                or state['models'].get(study)!=expected_model_pin):
            raise ValueError('model dependency mismatch')
        return state

    def append(self,record,*,checkpoint,expected_model_pin=None):
        record=deepcopy(record)
        with closing(self._connect()) as db:
            db.execute('BEGIN IMMEDIATE')
            try:
                audit,policy=self._observe(db)
                try:
                    state=self._validate_next(audit,policy,record,checkpoint,
                                              expected_model_pin,self.ledger_id)
                except ValueError:
                    # Never forget a successfully observed newer policy just
                    # because the request was denied. No event was written.
                    db.commit()
                    raise
                db.execute('INSERT INTO events VALUES (?,?)',
                           (state['seq'],canonical(record).decode('ascii')))
                # Preserve the committed (possibly not yet witnessed) tip too.
                db.execute('UPDATE trust_floor SET seq=?,head=? WHERE id=1',
                           (state['seq'],state['previous']))
                db.commit()
                return dict(checkpoint=(state['seq'],state['previous']),
                            consumed=frozenset(state['consumed']),
                            policy_pin=audit['policy_pin'],witnessed=False)
            except BaseException:
                if db.in_transaction:
                    db.rollback()
                raise


    def confirm_release(self,record,receipt):
        """Require post-commit independent witnessing before protected access.

        The trusted publisher must arrange a current witnessed view; its
        return value is ignored. A failed publication/confirmation burns the
        unit. This is not a distributed atomic transaction with the loader.
        """
        if self._publish_tip is None:
            raise ValueError('external witness publisher unavailable')
        if (type(record) is not dict or type(receipt) is not dict
                or record.get('body',{}).get('kind')!='CONSUME'
                or receipt.get('checkpoint')!=(record['body']['seq'],digest(record))):
            raise ValueError('invalid release receipt')
        self._publish_tip(deepcopy(record),deepcopy(receipt))
        audit=self.inspect(checkpoint=receipt['checkpoint'])
        if (not audit['records'] or audit['records'][-1]['status']!='SIGNATURE_VALID'
                or record['body']['unit'] not in audit['consumed']):
            raise ValueError('release quarantined')
        return audit['checkpoint']
