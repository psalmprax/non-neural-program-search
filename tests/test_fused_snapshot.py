"""Actual SQLite checks for the extracted snapshot I/O contract."""
import hashlib
import importlib.util
from pathlib import Path
import sqlite3
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('fused_snapshot', Path(__file__).resolve().parents[1] / 'src/scientia_x/fused_snapshot.py')
snapshot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(snapshot)


class CheckpointError(RuntimeError):
    pass


class FusedSnapshotTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.db = sqlite3.connect(Path(work.name) / 'state.db')
        self.addCleanup(self.db.close)
        self.db.execute('CREATE TABLE fused (id INTEGER PRIMARY KEY CHECK(id=1), body BLOB NOT NULL, digest TEXT NOT NULL)')
        self.db.commit()
        self.body = b'{"identity":"test","counts":{"vectors":1}}'
        self.kw = dict(max_bytes=128, error_type=CheckpointError)

    def read(self):
        return snapshot.read(self.db, identity='test', **self.kw)

    def insert(self, body, digest=None):
        if digest is None:
            digest = hashlib.sha256(body).hexdigest()
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO fused VALUES (1,?,?)', (body, digest))

    def test_roundtrip_and_missing_row(self):
        self.assertIsNone(self.read())
        with self.db:
            snapshot.write(self.db, self.body, **self.kw)
        self.assertEqual(self.read(), {'identity':'test', 'counts':{'vectors':1}})
        self.assertEqual(self.db.execute('SELECT body FROM fused').fetchone()[0], self.body)

    def test_invalid_json_and_nonobject(self):
        for body in (b'{', b'\xff', b'['*1100):
            with self.subTest(body=body[:10]):
                # Allow the nested payload through the byte guard to test JSON depth.
                self.kw['max_bytes'] = 4096
                self.insert(body)
                with self.assertRaisesRegex(CheckpointError, 'snapshot JSON'):
                    self.read()
        for body in (b'null', b'[]', b'42', b'"test"'):
            self.insert(body)
            with self.assertRaisesRegex(CheckpointError, 'snapshot object'):
                self.read()

    def test_checksum_identity_and_body_type(self):
        self.insert(self.body, 'bad')
        with self.assertRaisesRegex(CheckpointError, 'checksum'):
            self.read()
        self.insert(b'{"identity":"old"}')
        with self.assertRaisesRegex(CheckpointError, 'identity'):
            self.read()
        self.insert(self.body.decode(), hashlib.sha256(self.body).hexdigest())
        with self.assertRaisesRegex(CheckpointError, 'snapshot body'):
            self.read()

    def test_size_limits_do_not_replace_previous_state(self):
        self.insert(self.body)
        for body in (b'', b'x'*129, 'not bytes'):
            with self.assertRaisesRegex(CheckpointError, 'size limit'):
                with self.db:
                    snapshot.write(self.db, body, **self.kw)
            self.assertEqual(self.read()['counts'], {'vectors':1})
        self.insert(b'x'*129)
        with self.assertRaisesRegex(CheckpointError, 'snapshot size'):
            self.read()

    def test_caller_transaction_rolls_back_after_write(self):
        self.insert(self.body)
        with self.assertRaisesRegex(RuntimeError, 'injected'):
            with self.db:
                self.db.execute('BEGIN IMMEDIATE')
                snapshot.write(self.db, b'{"identity":"test","counts":{}}', **self.kw)
                raise RuntimeError('injected')
        self.assertEqual(self.read()['counts'], {'vectors':1})


if __name__ == '__main__':
    unittest.main()
