import copy
import random
import unittest
from scientia_x.axiom_obstruction import discover, METHODS
from scientia_x.axiom_obstruction_benchmark import (
    fixtures, benchmark, independent_oracle, audit_result, audit_trace, seal,
)

class ObstructionTests(unittest.TestCase):
    def test_exact_fibonacci_and_witness_replay(self):
        _,train,test=next(t for t in fixtures() if t[0]=="fibonacci")
        for method in METHODS:
            result=discover(train,method)
            self.assertEqual((result["status"],result["order"],result["candidate"]),
                             ("CONSISTENT",2,[0,1,1]))
            self.assertEqual(audit_result(result,train,test),"EVALUATION_MATCH")
            trace,head=seal(result["obstructions"],train)
            audit_trace(trace,train,head)
            if method=="obstruction":
                self.assertGreater(len(trace),0)
                bad=copy.deepcopy(trace)
                bad[0]["event"]["observed"]+=1
                with self.assertRaises(ValueError):
                    audit_trace(bad,train,head)
                # Rehashing does not turn a false witness into valid evidence.
                bad,head2=seal([item["event"] for item in bad],train)
                with self.assertRaises(ValueError):
                    audit_trace(bad,train,head2)

    def test_negative_controls(self):
        tasks={name:(train,test) for name,train,test in fixtures()}
        for method in METHODS:
            for name,status in (("constant","MULTIPLE"),("insufficient","INSUFFICIENT"),
                                ("outside-grammar","NO_CANDIDATE")):
                train,test=tasks[name]
                result=discover(train,method)
                self.assertEqual(result["status"],status)
                self.assertIsNone(result["candidate"])
                self.assertEqual(audit_result(result,train,test),"ABSTAIN")
            train,test=tasks["future-regime-change"]
            result=discover(train,method)
            self.assertEqual(result["status"],"CONSISTENT")
            self.assertEqual(audit_result(result,train,test),"EVALUATION_MISMATCH")
            result=discover(train,method,budget=1)
            self.assertEqual(result["status"],"UNRESOLVED_BUDGET")
            self.assertFalse(result["complete"])
            self.assertIsNone(result["candidate"])
            self.assertLessEqual(result["work"]["units"],1)

    def test_randomized_equivalence_with_independent_oracle(self):
        rng=random.Random(301)
        for i in range(24):
            k=rng.randint(1,3)
            c=[rng.randint(-2,2) for _ in range(k+1)]
            values=[rng.randint(-3,3) for _ in range(k)]
            while len(values)<10:
                values.append(c[0]+sum(c[j]*values[-j] for j in range(1,k+1)))
            if i%3==0:
                values[-1]+=1
            expected=independent_oracle(values)
            for method in METHODS:
                r=discover(values,method)
                self.assertEqual((r["status"],r["order"],r["candidate"]),expected)
                trace,head=seal(r["obstructions"],values)
                audit_trace(trace,values,head)
                self.assertEqual(r["work"]["units"],sum(r["work"][x] for x in
                    ("candidate_visits","row_checks","algebra_ops")))

    def test_forgery_and_input_bounds(self):
        train=(0,1,1,2,3,5,8,13)
        r=discover(train)
        self.assertEqual(r["status"],"CONSISTENT")
        incomplete=dict(r,complete=False)
        with self.assertRaises(ValueError):
            audit_result(incomplete,train,(21,))
        r["candidate"]=[0,1,0]
        with self.assertRaises(ValueError):
            audit_result(r,train,(21,))
        for invalid in ((),(True,2), (1.0,2), (10**13,2), (0,)*65):
            with self.assertRaises(ValueError):
                discover(invalid)
        with self.assertRaises(ValueError):
            discover(train,budget=True)

    def test_benchmark_preserves_mismatches_and_shared_inputs(self):
        r=benchmark(rounds=1)
        self.assertFalse(r["blind"])
        self.assertEqual(len(r["records"]),len(tuple(fixtures()))*len(METHODS))
        for name,_,_ in fixtures():
            records=[x for x in r["records"] if x["task"]==name]
            self.assertEqual(len({x["evidence_sha256"] for x in records}),1)
            self.assertEqual(len({x["verification"] for x in records}),1)
        for method in METHODS:
            self.assertEqual(r["summary"][method]["mismatches"],1)
