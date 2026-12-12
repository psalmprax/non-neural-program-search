import copy
import unittest
from fractions import Fraction
from scientia_x.axiom_relations import (
    acquire,replay,solve,verify,verify_certificate,verify_local_observations,
    dag_value,unpack,prod_power,fit,LOCAL_DEGREE,Work,CAP,
)
from scientia_x.axiom_relations_benchmark import fixtures,session,benchmark

class RelationTests(unittest.TestCase):
    def test_partial_panels_and_degree_certificate(self):
        for family in range(3):
            panels,tasks=fixtures(family)
            for panel in panels:
                self.assertEqual(fit(panel["rows"],LOCAL_DEGREE,Work(CAP))[0],"AMBIGUOUS")
            memory=acquire(panels)
            self.assertEqual(memory["status"],"SOURCE_CONSISTENT")
            self.assertEqual(verify_certificate(memory),4)
            self.assertEqual(replay(memory,panels),memory)
            for x in ((-2,3),(0,0),(3,-5)):
                self.assertEqual(dag_value(memory,x),sum(v*prod_power(x,k) for k,v in unpack(memory["certificate"]).items()))
            for arm in ("dag","flat"):
                result=session(arm,panels,tasks)
                self.assertEqual([r["verification"] for r in result["records"]],
                    ["EVALUATION_MATCH"]*6+["ABSTAIN","EVALUATION_MISMATCH","ABSTAIN"])
                self.assertEqual([r["target_degree"] for r in result["records"][:6]],[8]*6)
    def test_missing_and_conflicting_panels(self):
        panels,_=fixtures(0)
        self.assertEqual(acquire(panels[:1])["status"],"SOURCE_UNRESOLVED")
        altered=copy.deepcopy(panels)
        altered[1]["rows"]=((altered[0]["rows"][0][0],999),)+altered[1]["rows"][1:]
        with self.assertRaises(ValueError):
            acquire(altered)
        with self.assertRaises(ValueError):
            acquire(panels+(panels[0],))
        self.assertEqual(acquire(panels[2:])["status"],"CYCLIC_OR_MISSING")
    def test_certificate_tamper(self):
        panels,_=fixtures(0)
        memory=acquire(panels)
        bad=copy.deepcopy(memory)
        bad["certificate"][0][1]=str(Fraction(bad["certificate"][0][1])+1)
        with self.assertRaises(ValueError):
            verify_certificate(bad)
        with self.assertRaises(ValueError):
            replay(bad,panels)
        bad=copy.deepcopy(memory)
        bad["graph"][0]["coefficients"][0]="100"
        with self.assertRaises(ValueError):
            verify_local_observations(bad,panels)
    def test_target_evidence_isolation(self):
        panels,tasks=fixtures(1)
        name,train,test=tasks[0]
        a=session("dag",panels,((name,train,test),))
        b=session("dag",panels,((name,train,tuple((x,y+1) for x,y in test)),))
        self.assertEqual(a["memory"],b["memory"])
        self.assertEqual(a["records"][0]["coefficients"],b["records"][0]["coefficients"])
        self.assertEqual(b["records"][0]["verification"],"EVALUATION_MISMATCH")
        with self.assertRaises(ValueError):
            session("dag",panels,((name,train,train),))
    def test_equal_source_control_and_dense_limits(self):
        r=benchmark(rounds=1)
        self.assertEqual(len(r["sessions"]),12)
        self.assertTrue(r["dag_flat"]["matched_outcomes"])
        for arm in ("dag","flat"):
            self.assertEqual(r["summary"][arm]["degree8_matches"],18)
            self.assertEqual(r["summary"][arm]["training_mismatches"],0)
        for arm in ("dense4","dense8"):
            self.assertEqual(r["summary"][arm]["matches"],0)
