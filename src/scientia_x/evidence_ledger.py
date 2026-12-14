"""Bounded signed evidence ledger, with incremental replay.

Trust roots, a single authoritative database and independently retained checkpoints
are deployment requirements. Logical ordering is not a trusted wall clock.
"""
import hashlib
import json
import re
import sqlite3
from contextlib import closing
from threading import RLock
from types import MappingProxyType
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization

ZERO = '0' * 64
ROLES = {'MODEL': 'model', 'CALIBRATION': 'calibration', 'CONSUME': 'evaluator'}
MAX_EVENTS = 4096


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=True, allow_nan=False).encode('ascii')


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def _hex(value, size=64):
    return type(value) is str and re.fullmatch('[0-9a-f]{%d}' % size, value) is not None


def _id(value):
    return type(value) is str and re.fullmatch(r'[A-Za-z0-9._:-]{1,128}', value) is not None


def sign_event(private_key, *, ledger_id, seq, previous, kind, study, pin, parent=ZERO, unit=None):
    body = dict(version=1, ledger_id=ledger_id, seq=seq, previous=previous,
                kind=kind, study=study, pin=pin, parent=parent, unit=unit)
    return dict(body=body, signature=private_key.sign(canonical(body)).hex())


def _trust(ledger_id, keys):
    if not _id(ledger_id) or set(keys) != set(ROLES.values()):
        raise ValueError('invalid trust configuration')
    if any(not isinstance(k, Ed25519PublicKey) for k in keys.values()):
        raise ValueError('expected Ed25519 public keys')
    if len({k.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
            for k in keys.values()}) != len(keys):
        raise ValueError('roles require distinct keys')


def _empty():
    return dict(seq=0, previous=ZERO, models={}, calibrations={}, consumed=set())


def _apply(state, record, ledger_id, keys):
    i, previous = state['seq'] + 1, state['previous']
    models, calibrations, consumed = (state[k] for k in ('models', 'calibrations', 'consumed'))
    if i > MAX_EVENTS:
        raise ValueError('journal limit')
    if type(record) is not dict or set(record) != {'body', 'signature'}:
        raise ValueError('invalid record')
    body, signature = record['body'], record['signature']
    if type(body) is not dict or set(body) != {'version','ledger_id','seq','previous','kind','study','pin','parent','unit'}:
        raise ValueError('invalid body')
    kind, study, pin, parent, unit = (body[k] for k in ('kind','study','pin','parent','unit'))
    if (type(body['version']) is not int or body['version'] != 1 or body['ledger_id'] != ledger_id
            or type(body['seq']) is not int or body['seq'] != i or body['previous'] != previous
            or type(kind) is not str or kind not in ROLES or not _id(study) or not _hex(pin)
            or not _hex(parent) or not _hex(signature, 128)
            or (not _id(unit) if kind == 'CONSUME' else unit is not None)):
        raise ValueError('invalid chain or event')
    try:
        keys[ROLES[kind]].verify(bytes.fromhex(signature), canonical(body))
    except InvalidSignature as exc:
        raise ValueError('invalid signature') from exc
    if kind == 'MODEL':
        if study in models or parent != ZERO or unit is not None:
            raise ValueError('duplicate or invalid model')
        models[study] = pin
    elif kind == 'CALIBRATION':
        if study not in models or parent != models[study] or study in calibrations or unit is not None:
            raise ValueError('calibration before model or duplicate')
        calibrations[study] = pin
    else:
        if (study not in calibrations or parent != calibrations[study] or not _id(unit)
                or unit in consumed):
            raise ValueError('invalid or already consumed evaluation')
        consumed.add(unit)
    state['seq'], state['previous'] = i, digest(record)


def _replay_state(events, *, ledger_id, keys, checkpoint=None):
    _trust(ledger_id, keys)
    if not isinstance(events, (list, tuple)) or len(events) > MAX_EVENTS:
        raise ValueError('journal limit')
    state = _empty()
    prefixes = [ZERO]
    for record in events:
        _apply(state, record, ledger_id, keys)
        prefixes.append(state['previous'])
    if checkpoint is not None:
        if (not isinstance(checkpoint, (tuple, list)) or len(checkpoint) != 2
                or type(checkpoint[0]) is not int or not 0 <= checkpoint[0] <= len(events)
                or not _hex(checkpoint[1]) or prefixes[checkpoint[0]] != checkpoint[1]):
            raise ValueError('checkpoint mismatch: rollback or fork')
    return state


def _receipt(state):
    return dict(checkpoint=(state['seq'], state['previous']), consumed=frozenset(state['consumed']))


def replay(events, *, ledger_id, keys, checkpoint=None):
    return _receipt(_replay_state(events, ledger_id=ledger_id, keys=keys, checkpoint=checkpoint))


class Journal:
    """Full replay reference; use IncrementalJournal for the release adapter."""
    def __init__(self, path, *, ledger_id, keys):
        self.path, self.ledger_id, self.keys = str(path), ledger_id, MappingProxyType(dict(keys))
        replay([], ledger_id=ledger_id, keys=keys)
        with closing(sqlite3.connect(self.path)) as db:
            db.execute('CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY, record TEXT NOT NULL)')
            db.commit()

    def _read(self, db):
        rows = db.execute('SELECT seq, CASE WHEN length(record)<=8192 THEN record ELSE NULL END '
                          'FROM events ORDER BY seq LIMIT ?', (MAX_EVENTS+1,)).fetchall()
        if len(rows) > MAX_EVENTS or any(seq != i or type(raw) is not str or len(raw)>8192 for i,(seq,raw) in enumerate(rows,1)):
            raise ValueError('invalid stored journal')
        return [json.loads(raw) for _,raw in rows]

    def _schema(self, db):
        schema = db.execute("SELECT type, name, sql FROM main.sqlite_master "
                            "ORDER BY type, name LIMIT 2").fetchall()
        if schema != [('table', 'events', 'CREATE TABLE events(seq INTEGER PRIMARY KEY, record TEXT NOT NULL)')]:
            raise ValueError('unexpected journal schema')

    def inspect(self, *, checkpoint=None):
        with closing(sqlite3.connect(self.path)) as db:
            db.execute('BEGIN')
            self._schema(db)
            return replay(self._read(db), ledger_id=self.ledger_id, keys=self.keys, checkpoint=checkpoint)

    def append(self, record, *, checkpoint):
        with closing(sqlite3.connect(self.path, timeout=5, isolation_level=None)) as db:
            db.execute('BEGIN IMMEDIATE')
            try:
                self._schema(db)
                events = self._read(db)
                current = replay(events, ledger_id=self.ledger_id, keys=self.keys, checkpoint=checkpoint)
                if checkpoint is None or tuple(checkpoint) != current['checkpoint']:
                    raise ValueError('stale or absent append checkpoint')
                result = replay(events+[record], ledger_id=self.ledger_id, keys=self.keys)
                db.execute('INSERT INTO events VALUES (?,?)', (len(events)+1, canonical(record).decode('ascii')))
                db.commit()
                return result
            except BaseException:
                db.rollback()
                raise


class IncrementalJournal(Journal):
    """External SQLite writes force replay; direct filesystem attacks are out of scope."""
    def __init__(self, path, *, ledger_id, keys):
        super().__init__(path, ledger_id=ledger_id, keys=keys)
        self._lock = RLock()
        self._db = sqlite3.connect(self.path, timeout=5, isolation_level=None,
                                   check_same_thread=False)
        self._state = None
        self._version = None

    def close(self):
        with self._lock:
            self._state = None
            self._db.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def append(self, record, *, checkpoint, expected_model_pin=None):
        if (not isinstance(checkpoint, (tuple, list)) or len(checkpoint) != 2
                or type(checkpoint[0]) is not int or not 0 <= checkpoint[0] <= MAX_EVENTS
                or not _hex(checkpoint[1])):
            raise ValueError('stale or absent append checkpoint')
        with self._lock:
            db = self._db
            db.execute('BEGIN IMMEDIATE')
            try:
                version = db.execute('PRAGMA data_version').fetchone()[0]
                if self._state is None or self._version != version:
                    self._schema(db)
                    state = _replay_state(self._read(db), ledger_id=self.ledger_id,
                                          keys=self.keys, checkpoint=checkpoint)
                else:
                    state = self._state
                current = (state['seq'], state['previous'])
                if tuple(checkpoint) != current:
                    raise ValueError('stale or absent append checkpoint')
                tip = db.execute('SELECT seq, CASE WHEN length(record)<=8192 '
                                 'THEN record ELSE NULL END FROM events '
                                 'ORDER BY seq DESC LIMIT 1').fetchone()
                if current[0] == 0:
                    if tip is not None:
                        raise ValueError('stored tip mismatch')
                elif (tip is None or tip[0] != current[0] or type(tip[1]) is not str
                      or digest(json.loads(tip[1])) != current[1]):
                    raise ValueError('stored tip mismatch')
                if expected_model_pin is not None:
                    body = record.get('body') if type(record) is dict else None
                    if (not _hex(expected_model_pin) or type(body) is not dict
                            or body.get('kind') != 'CONSUME' or not _id(body.get('study'))
                            or state['models'].get(body['study']) != expected_model_pin):
                        raise ValueError('model dependency mismatch')
                _apply(state, record, self.ledger_id, self.keys)
                db.execute('INSERT INTO events VALUES (?,?)',
                           (state['seq'], canonical(record).decode('ascii')))
                db.commit()
                self._state, self._version = state, version
                return _receipt(state)
            except BaseException:
                self._state = None
                self._version = None
                db.rollback()
                raise
