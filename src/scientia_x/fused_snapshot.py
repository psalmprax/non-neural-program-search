"""Bounded SQLite snapshot I/O for persistent fused search.

The caller owns the connection, transaction, schema, identity and semantic
validation. Checksums detect corruption, not an adversarial database owner.
"""
import hashlib
import json


def read(db, *, identity, max_bytes, error_type):
    row = db.execute('SELECT length(body),digest FROM fused WHERE id=1').fetchone()
    if row is None:
        return None
    length, digest = row
    if type(length) is not int or not 0 < length <= max_bytes:
        raise error_type('snapshot size')
    body = db.execute('SELECT body FROM fused WHERE id=1').fetchone()[0]
    if type(body) is not bytes or len(body) != length:
        raise error_type('snapshot body')
    if hashlib.sha256(body).hexdigest() != digest:
        raise error_type('snapshot checksum')
    try:
        state = json.loads(body)
    except (ValueError, RecursionError) as exc:
        raise error_type('snapshot JSON') from exc
    if type(state) is not dict:
        raise error_type('snapshot object')
    if state.get('identity') != identity:
        raise error_type('snapshot identity')
    return state


def write(db, body, *, max_bytes, error_type):
    if type(body) is not bytes or not 0 < len(body) <= max_bytes:
        raise error_type('snapshot size limit')
    db.execute('INSERT OR REPLACE INTO fused VALUES (1,?,?)',
               (body, hashlib.sha256(body).hexdigest()))
