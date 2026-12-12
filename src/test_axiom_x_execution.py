import hashlib
import tempfile
import unittest
from pathlib import Path
from scientia_x.axiom_execution import execute,verify

class ExecutionTests(unittest.TestCase):
    def test_authentication_and_timeout(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"fixture"
            p.write_text("#!/bin/sh\nprintf '%s\\n' \"$1\"\n")
            p.chmod(0o700)
            digest=hashlib.sha256(p.read_bytes()).hexdigest()
            key=b"x"*32
            record=execute(p,digest,7,"fixture-1",key)
            self.assertEqual(record["measurement"],7)
            self.assertTrue(verify(record,key))
            self.assertFalse(verify(dict(record,measurement=8),key))
            with self.assertRaises(ValueError):
                execute(p,"0"*64,7,"fixture-2",key)
            p.write_text("#!/bin/sh\nsleep 5\n")
            digest=hashlib.sha256(p.read_bytes()).hexdigest()
            with self.assertRaises(TimeoutError):
                execute(p,digest,7,"fixture-3",key,timeout=.1)
