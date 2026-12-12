import math
import os
import tempfile
import unittest

from scientia_x.axiom_bridge import NativePolynomialPredictor,PolynomialCandidate
from scientia_x.axiom_continuous_bridge import ContinuousAxiomSession


class PurePredictor:
    def predict(self,p,x):
        return p.a*x*x+p.b*x+p.c


CANDIDATES=[
    PolynomialCandidate("linear",0,2,0,prior=.25),
    PolynomialCandidate("quadratic",1,1,0,prior=.75),
]


class ContinuousBridgeTests(unittest.TestCase):
    def test_gaussian_observation_cost_and_replay(self):
        from scientia_x.core import EvidenceLedger
        with tempfile.TemporaryDirectory() as root:
            path=os.path.join(root,"continuous.sqlite3")
            ledger=EvidenceLedger(path)
            s=ContinuousAxiomSession(CANDIDATES,PurePredictor(),[(2,1.0),(3,3.0)],
                                     sigma=.3,ledger=ledger)
            best=s.plan(draws=200,seed=17,max_cost=1.5)
            self.assertIsNotNone(best)
            self.assertEqual(best.x,2)
            result=s.observe(best,5.8,observation_id="observation-001",source="fixture-simulator")
            self.assertGreater(result.probabilities["quadratic"],.75)
            self.assertTrue(math.isfinite(result.log_evidence))
            self.assertTrue(ledger.verify())
            ledger.close()
            reopened=EvidenceLedger(path)
            restored=ContinuousAxiomSession(CANDIDATES,PurePredictor(),
                [(2,1.0),(3,3.0)],sigma=.3,ledger=reopened)
            self.assertAlmostEqual(restored.posterior["quadratic"],result.probabilities["quadratic"])
            with self.assertRaises(ValueError):
                restored.observe(best,5.8,observation_id="repeat",source="fixture-simulator")
            reopened.close()

    def test_invalid_or_overflow_predictions_fail_closed(self):
        class Failing:
            def predict(self,p,x):
                raise RuntimeError("predictor failed")
        with self.assertRaises(RuntimeError):
            ContinuousAxiomSession(CANDIDATES,Failing(),[(2,1.0)],sigma=.3)
        with self.assertRaises(ValueError):
            ContinuousAxiomSession(CANDIDATES,PurePredictor(),[(2,1.0)],sigma=0)
        with self.assertRaises(ValueError):
            ContinuousAxiomSession(CANDIDATES,PurePredictor(),[(2,1.0),(2,2.0)],sigma=.3)

    def test_calibration_and_censoring(self):
        from scientia_x.axiom_calibration import calibrate
        from scientia_x.continuous import IntervalCensoredMeasurement
        c=calibrate([-.2,.2,-.3,.3]*10,[.05,.25,2.0],source="synthetic-reference-fixture")
        self.assertGreater(c.weights[1],.99)
        self.assertAlmostEqual(sum(c.weights),1)
        s=ContinuousAxiomSession(CANDIDATES,PurePredictor(),[(2,1.0)],sigma=.3,calibration=c)
        best=s.plan(draws=200,seed=17)
        self.assertIsNotNone(best)
        result=s.observe(best,IntervalCensoredMeasurement(5.5,6.5),observation_id="censored",source="fixture")
        self.assertGreater(result.probabilities["quadratic"],.75)
        s.archive.ledger.close()
        with self.assertRaises(ValueError):
            calibrate([float("nan"),0],[.1,1],source="fixture")

    def test_native_checked_predictor(self):
        exe=os.environ.get("AXIOM_X_ORACLE")
        if not exe:
            self.skipTest("AXIOM_X_ORACLE not available")
        s=ContinuousAxiomSession(CANDIDATES,NativePolynomialPredictor(exe),
                                 [(2,1.0)],sigma=.4)
        self.assertIsNotNone(s.plan(draws=100))
        s.archive.ledger.close()


if __name__=="__main__":
    unittest.main()
