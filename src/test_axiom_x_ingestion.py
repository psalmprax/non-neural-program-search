import hashlib
import hmac
import tempfile
import unittest
from pathlib import Path
from scientia_x.axiom_execution import canonical
from scientia_x.axiom_ingestion import EvidenceInbox

class InboxTests(unittest.TestCase):
    def test_persistent_replay_and_binding(self):
        key=b"k"*32
        digest="a"*64
        r={"schema":"axiom-execution-v1","nonce":"request-1","x":2,"measurement":6.1,"executable_sha256":digest}
        r["hmac_sha256"]=hmac.new(key,canonical(r),hashlib.sha256).hexdigest()
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"inbox.sqlite"
            inbox=EvidenceInbox(path,key=key,approved_digest=digest)
            for record,x,nonce in [(dict(r,measurement=7),2,"request-1"),(r,3,"request-1"),(r,2,"request-2")]:
                with self.assertRaises(ValueError):
                    inbox.accept(record,expected_x=x,expected_nonce=nonce)
            self.assertEqual(len(inbox.accept(r,expected_x=2,expected_nonce="request-1")),64)
            inbox.close()
            inbox=EvidenceInbox(path,key=key,approved_digest=digest)
            with self.assertRaisesRegex(ValueError,"replayed"):
                inbox.accept(r,expected_x=2,expected_nonce="request-1")
            inbox.close()
