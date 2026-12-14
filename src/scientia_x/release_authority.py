"""Bounded shared release gate for a single trusted authorization domain.

Every protected loader and policy mutation must use the same authoritative
SQLite database, with reliable locking/durability. Callbacks are trusted
service code, never untrusted request objects. No distributed consensus.
"""
from contextlib import closing
import re
import sqlite3

MAX_UNITS = 65536
_SCOPE = 'CREATE TABLE scope(id INTEGER PRIMARY KEY CHECK(id=1), domain TEXT NOT NULL)'
_UNITS = 'CREATE TABLE units(unit TEXT PRIMARY KEY NOT NULL, query_pin TEXT NOT NULL) WITHOUT ROWID'


def _valid_id(value):
    return type(value) is str and re.fullmatch(r'[A-Za-z0-9._:-]{1,128}', value) is not None


class ReleaseAuthority:
    def __init__(self, path, *, domain):
        if not _valid_id(domain):
            raise ValueError('invalid authorization domain')
        self.path, self.domain = str(path), domain
        with closing(self._connect()) as db:
            db.execute('BEGIN IMMEDIATE')
            try:
                if not self._schema(db):
                    db.execute(_SCOPE)
                    db.execute(_UNITS)
                    db.execute('INSERT INTO scope VALUES (1,?)', (domain,))
                self._check(db)
                db.commit()
            except BaseException:
                db.rollback()
                raise

    def _connect(self):
        db = sqlite3.connect(self.path, timeout=5, isolation_level=None)
        db.execute('PRAGMA synchronous=FULL')
        return db

    @staticmethod
    def _schema(db):
        return db.execute('SELECT type,name,sql FROM main.sqlite_master ORDER BY type,name LIMIT 3').fetchall()

    def _check(self, db):
        if self._schema(db) != [('table','scope',_SCOPE),('table','units',_UNITS)]:
            raise ValueError('unexpected release authority schema')
        if db.execute('SELECT * FROM scope LIMIT 2').fetchall() != [(1,self.domain)]:
            raise ValueError('authorization domain mismatch')

    def _reserve(self, unit, query_pin):
        with closing(self._connect()) as db:
            db.execute('BEGIN IMMEDIATE')
            try:
                self._check(db)
                if db.execute('SELECT 1 FROM units WHERE unit=?',(unit,)).fetchone():
                    raise ValueError('evaluation unit already reserved')
                if db.execute('SELECT COUNT(*) FROM units').fetchone()[0] >= MAX_UNITS:
                    raise ValueError('release authority capacity exhausted')
                db.execute('INSERT INTO units VALUES (?,?)',(unit,query_pin))
                # Durably burn the unit before any protected operation.
                db.commit()
            except BaseException:
                db.rollback()
                raise

    def release(self, unit, query_pin, *, verify, load):
        """Reserve once, then verify and load under the policy mutation lock.

        Any failure after reservation permanently burns the unit. There is
        intentionally no retry/resume API and no rollback of reservations.
        verify must raise on denial; load is the actual trusted label reader.
        """
        if (not _valid_id(unit) or type(query_pin) is not str
                or re.fullmatch('[0-9a-f]{64}',query_pin) is None
                or not callable(verify) or not callable(load)):
            raise ValueError('invalid release request')
        self._reserve(unit,query_pin)
        with closing(self._connect()) as db:
            db.execute('BEGIN IMMEDIATE')
            try:
                self._check(db)
                if db.execute('SELECT query_pin FROM units WHERE unit=?',(unit,)).fetchone() != (query_pin,):
                    raise ValueError('reservation missing or altered')
                # Callbacks must not acquire this coordinator again. The
                # lock serializes compliant policy changes with label access.
                if verify() is not True:
                    raise ValueError('release verification denied')
                result = load()
                db.commit()
                return result
            except BaseException:
                db.rollback()
                raise

    def update_policy(self, apply):
        """Run trusted policy publication under the same release lock.

        External publication is not rolled back by SQLite; on failure the
        current-view service must fail closed until its state is reconciled.
        """
        if not callable(apply):
            raise ValueError('invalid policy publisher')
        with closing(self._connect()) as db:
            db.execute('BEGIN IMMEDIATE')
            try:
                self._check(db)
                result = apply()
                db.commit()
                return result
            except BaseException:
                db.rollback()
                raise

    def reserved(self, unit):
        if not _valid_id(unit):
            raise ValueError('invalid unit')
        with closing(self._connect()) as db:
            db.execute('BEGIN')
            self._check(db)
            return db.execute('SELECT query_pin FROM units WHERE unit=?',(unit,)).fetchone() is not None
