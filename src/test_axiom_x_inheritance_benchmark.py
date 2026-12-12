import os
import unittest
from unittest.mock import patch
from scientia_x.axiom_benchmark import Task
from scientia_x.axiom_inheritance_benchmark import (
    ast_value, fixtures, run_session, validate_tasks, benchmark, verify,
)

class InheritanceTests(unittest.TestCase):
    def test_exact_controls_and_accounting(self):
        r = run_session(fixtures(), "exact")
        self.assertEqual(r["acquisition_ns"], 0)
        self.assertGreaterEqual(r["total_cpu_ns"], 0)
        self.assertEqual(r["total_wall_ns"], r["overhead_ns"] + sum(
            t["search_ns"]+t["verification_ns"] for t in r["tasks"]))
        self.assertEqual([t["verification"] for t in r["tasks"]],
                         ["EVALUATION_MATCH"]*5+["ABSTAIN"]*2)

    def test_verifier_and_leakage_controls(self):
        self.assertEqual(ast_value(["mul",["var",0],["const",2]], 3), 6)
        for malformed in (["var",1], ["const",True], ["unknown"], ["add",["var",0]]):
            with self.assertRaises(ValueError):
                ast_value(malformed, 1)
        t = Task("a",4,((0,0),),((1,2),))
        self.assertEqual(verify(t, lambda x:x), "EVALUATION_MISMATCH")
        self.assertEqual(verify(t, lambda x:1), "TRAINING_MISMATCH")
        with self.assertRaises(ValueError):
            validate_tasks([Task("a",4,((0,0),),((0,1),))])
        with self.assertRaises(ValueError):
            validate_tasks([t,t])

    def test_native_receives_training_only(self):
        import json
        from types import SimpleNamespace
        t = Task("do-not-send",4,((0,0),(1,2)),((99,12345),))
        result = dict(acquisition_ns=0, concept_count=0, tasks=[
            dict(status="MULTIPLE", complete=True, unresolved=0, survivors=2,
                 expression=None, attempts=1, evaluations=2, search_ns=0)])
        with patch("scientia_x.axiom_inheritance_benchmark.subprocess.run",
                   return_value=SimpleNamespace(stdout=json.dumps(result))) as native:
            r = run_session([t],"learned","binary")
            self.assertEqual(native.call_args.args[0],["binary","learned","0:0,1:2"])
            self.assertEqual(r["tasks"][0]["verification"],"ABSTAIN")

    @unittest.skipUnless(os.environ.get("AXIOM_X_INHERITANCE"),"native binary unavailable")
    def test_native_inheritance_controls(self):
        result = benchmark(os.environ["AXIOM_X_INHERITANCE"], rounds=1)
        self.assertFalse(result["blind"])
        self.assertEqual(len(result["sessions"]),4)
        arms = {r["arm"]:r for r in result["sessions"]}
        for arm in ("manual","learned"):
            r = arms[arm]
            self.assertEqual(r["concept_count"],1)
            self.assertEqual(r["tasks"][0]["verification"],"EVALUATION_MATCH")
            self.assertEqual(r["tasks"][-1]["status"],"CONTRADICTORY")
            self.assertEqual(r["tasks"][-1]["verification"],"ABSTAIN")
        self.assertEqual(arms["primitive"]["tasks"][0]["status"],"NO_CANDIDATE")
        self.assertEqual(arms["primitive"]["concept_count"],0)
        for r in arms.values():
            self.assertGreaterEqual(r["overhead_ns"],0)
            self.assertGreaterEqual(r["total_cpu_ns"],0)
