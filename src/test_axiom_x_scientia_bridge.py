"""Developed controls for the AXIOM-X/SCIENTIA-X boundary."""
import math
import os
import tempfile
import unittest

from scientia_x.axiom_bridge import (
    AxiomScientiaSession, NativePolynomialPredictor, PolynomialCandidate,
)
from scientia_x.core import EvidenceLedger
from scientia_x.axiom_bridge import SelectedExperiment
from scientia_x.axiom_verification import check_polynomial_identity


class PurePredictor:
    def predict(self,c,x):
        return c.a*x*x+c.b*x+c.c


CANDIDATES = (
    PolynomialCandidate("linear",0,2,0,prior=0.25),
    PolynomialCandidate("quadratic",1,1,0,prior=0.75),
)


class BridgeTests(unittest.TestCase):
    def test_bayesian_cost_noise_and_replay(self):
        with tempfile.TemporaryDirectory() as directory:
            path=os.path.join(directory,"evidence.sqlite3")
            ledger=EvidenceLedger(path)
            s=AxiomScientiaSession(CANDIDATES,PurePredictor(),ledger=ledger)
            plan=s.plan([(2,1.0),(3,10.0)],sigma=0.2,max_cost=2.0)
            self.assertEqual(plan.status,"SELECTED")
            self.assertEqual(plan.selected.x,2)
            self.assertGreater(plan.selected.score.expected_information_gain_bits,0.0)
            before=dict(s.posterior)
            snapshot=s.execute(plan.selected,lambda x: 5.9,observation_id="measurement-001",source="simulator-fixture-v1")
            self.assertGreater(snapshot.probabilities["quadratic"],before["quadratic"])
            self.assertLess(snapshot.probabilities["quadratic"],1.0)
            self.assertEqual(s.plan([(2,1.0)],sigma=0.2).status,"NO_DISTINCTION")
            self.assertTrue(ledger.verify())
            ledger.close()
            again=EvidenceLedger(path)
            restored=AxiomScientiaSession(CANDIDATES,PurePredictor(),ledger=again)
            self.assertAlmostEqual(restored.posterior["quadratic"],snapshot.probabilities["quadratic"])
            self.assertTrue(again.verify())
            again.close()

    def test_fail_closed_missing_observation_and_invalid_models(self):
        s=AxiomScientiaSession(CANDIDATES,PurePredictor())
        self.assertEqual(s.plan([(0,1.0)],sigma=0.2).status,"NO_DISTINCTION")
        self.assertEqual(s.plan([(2,1.0)],sigma=0.2,max_cost=0.5).status,
                         "NO_AFFORDABLE_INFORMATIVE_EXPERIMENT")
        self.assertEqual(s.plan([(2,1.0)],sigma=0.2).status,"SELECTED")
        result=s.plan([(2,1.0),(2,2.0)],sigma=0.2)
        self.assertEqual(result.status,"INVALID_INPUT")
        with self.assertRaises(ValueError):
            s.observe(s.plan([(3,1.0)],sigma=0.2).selected,float("nan"),
                      observation_id="bad",source="test")
        self.assertEqual(len([e for e in s.archive.ledger.events if e.event_type.endswith("observation_recorded")]),0)
        with self.assertRaises(ValueError):
            s.plan([(2,1.0)],sigma=0.0)
        s.archive.ledger.close()

    def test_verified_identity_and_nonidentity(self):
        ledger=EvidenceLedger()
        x=("var","x")
        target=("mul",x,("add",x,("const",1)))
        verified=check_polynomial_identity(CANDIDATES[1],target,ledger=ledger)
        self.assertEqual(verified.status,"VERIFIED_EQUIVALENT")
        rejected=check_polynomial_identity(CANDIDATES[0],target,ledger=ledger)
        self.assertEqual(rejected.status,"NOT_EQUIVALENT")
        self.assertTrue(ledger.verify())
        ledger.close()

    def test_likelihood_forgery_is_rejected(self):
        from scientia_x.core import Experiment
        s=AxiomScientiaSession(CANDIDATES,PurePredictor())
        selected=s.plan([(2,1.0)],sigma=0.25).selected
        original=selected.experiment
        forged=Experiment(original.experiment_id,original.description,original.cost,
                          {hid:{"bin:0":0.5,"bin:1":0.5} for hid in selected.predictions},
                          metadata=original.to_dict()["metadata"])
        tampered=SelectedExperiment(selected.x,selected.noise_sigma,
            selected.thresholds,selected.predictions,forged,selected.score)
        with self.assertRaisesRegex(ValueError,"recorded plan"):
            s.observe(tampered,5.9,observation_id="forgery",source="fixture")
        self.assertEqual(dict(s.posterior),{"linear":0.25,"quadratic":0.75})
        s.archive.ledger.close()

    def test_multistep_policy_and_failed_execution_evidence(self):
        s=AxiomScientiaSession(CANDIDATES,PurePredictor())
        policy=s.plan_adaptive([(2,1.0),(3,2.0)],sigma=0.25,
                               total_budget=2.0,max_search_nodes=200)
        self.assertIn(policy["status"],("PLANNED","NO_INFORMATIVE_PLAN"))
        self.assertEqual(policy["status"],"PLANNED")
        selected=s.plan([(2,1.0)],sigma=0.25).selected
        def fail(_x):
            raise OSError("fixture simulator is unavailable")
        with self.assertRaises(OSError):
            s.execute(selected,fail,observation_id="failed-001",source="fixture")
        self.assertEqual(dict(s.posterior),{"linear":0.25,"quadratic":0.75})
        failures=[event for event in s.archive.ledger.events
                  if event.event_type=="axiom_x.experiment_execution_failed"]
        self.assertEqual(len(failures),1)
        self.assertTrue(s.archive.ledger.verify())
        s.archive.ledger.close()

    def test_out_of_model_support_is_not_promoted(self):
        s=AxiomScientiaSession(CANDIDATES,PurePredictor())
        selected=s.plan([(2,1.0)],sigma=0.25).selected
        with self.assertRaisesRegex(ValueError,"outside all model predictions"):
            s.observe(selected,1000,observation_id="outlier-001",source="fixture")
        self.assertEqual(dict(s.posterior),{"linear":0.25,"quadratic":0.75})
        events=[e for e in s.archive.ledger.events
                if e.event_type=="axiom_x.out_of_model_support"]
        self.assertEqual(len(events),1)
        self.assertTrue(s.archive.ledger.verify())
        s.archive.ledger.close()

    def test_native_checked_execution(self):
        path=os.environ.get("AXIOM_X_ORACLE")
        if not path:
            self.skipTest("AXIOM_X_ORACLE not available")
        p=NativePolynomialPredictor(path)
        self.assertEqual(p.predict(CANDIDATES[1],4),20)
        with self.assertRaises(RuntimeError):
            p.predict(PolynomialCandidate("large",1,0,0),2**63-1)
        s=AxiomScientiaSession(CANDIDATES,p)
        self.assertEqual(s.plan([(2,1.0)],sigma=0.3).status,"SELECTED")
        s.archive.ledger.close()


if __name__=="__main__":
    unittest.main()
