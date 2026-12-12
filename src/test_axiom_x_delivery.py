import hashlib
import hmac
import tempfile
import unittest
from pathlib import Path
from scientia_x.axiom_execution import canonical
from scientia_x.axiom_ingestion import EvidenceInbox
from scientia_x.axiom_delivery import deliver
from scientia_x.axiom_bridge import PolynomialCandidate
from scientia_x.axiom_continuous_bridge import ContinuousAxiomSession
from scientia_x.core import EvidenceLedger

class Predictor:
    def predict(self,c,x):
        return c.a*x*x+c.b*x+c.c

class DeliveryTests(unittest.TestCase):
    def test_restart_idempotence(self):
        key=b"k"*32
        digest="a"*64
        r={"schema":"axiom-execution-v1","nonce":"request-1","x":2,"measurement":5.9,"executable_sha256":digest}
        r["hmac_sha256"]=hmac.new(key,canonical(r),hashlib.sha256).hexdigest()
        candidates=[PolynomialCandidate("linear",0,2,0),PolynomialCandidate("quadratic",1,1,0)]
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            inbox=EvidenceInbox(root/"inbox.db",key=key,approved_digest=digest)
            inbox.accept(r,expected_x=2,expected_nonce="request-1")
            ledger=EvidenceLedger(root/"ledger.db")
            s=ContinuousAxiomSession(candidates,Predictor(),[(2,1.0)],sigma=.3,ledger=ledger)
            with self.assertRaises(ValueError):
                deliver(inbox,s.archive,"request-1","wrong",expected_x=2)
            result=deliver(inbox,s.archive,"request-1","axiom-x-continuous:x=2",expected_x=2)
            self.assertGreater(result.probabilities["quadratic"],.5)
            count=len(ledger.events)
            ledger.close()
            inbox.close()
            inbox=EvidenceInbox(root/"inbox.db",key=key,approved_digest=digest)
            ledger=EvidenceLedger(root/"ledger.db")
            s=ContinuousAxiomSession(candidates,Predictor(),[(2,1.0)],sigma=.3,ledger=ledger)
            again=deliver(inbox,s.archive,"request-1","axiom-x-continuous:x=2",expected_x=2)
            self.assertEqual(dict(again.probabilities),dict(result.probabilities))
            self.assertEqual(len(ledger.events),count)
            self.assertTrue(ledger.verify())
            ledger.close()
            inbox.close()
