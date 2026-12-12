import copy
import json
import random
import unittest
from unittest.mock import patch
from scientia_x.axiom_obstruction_transfer import (
    acquire, replay, solve, verify, ARMS, FULL, fit, CAP, Work,
)
from scientia_x.axiom_obstruction_transfer_benchmark import (
    sources, fixtures, points, observations, session, benchmark,
)

class TransferTests(unittest.TestCase):
    def test_acquisition_and_replay(self):
        src=sources()
        for method in ("successful","obstruction"):
            memory=acquire(src,method)
            self.assertEqual(replay(json.loads(json.dumps(memory)),src),((0,2),(1,3)))
            bad=copy.deepcopy(memory)
            bad["selected"]=[[0,0]]
            with self.assertRaises(ValueError):
                replay(bad,src)
            bad=copy.deepcopy(memory)
            bad["events"][0]["event"]["evidence"]["features"]=[]
            with self.assertRaises(ValueError):
                replay(bad,src)
            with self.assertRaises(ValueError):
                replay(memory,src[::-1])
            with self.assertRaises(ValueError):
                acquire((src[0],src[0]),method)
            with self.assertRaises(ValueError):
                acquire((src[0],src[0][::-1]),method)
        self.assertEqual(acquire(src,"obstruction")["events"][4]["event"]["evidence"]["status"],
                         "NO_AFFINE_OBSTRUCTION")
        self.assertEqual(acquire(src,"obstruction")["events"][5]["event"]["evidence"]["status"],
                         "UNRESOLVED_REPAIR")

    def test_exact_incremental_equivalence(self):
        rng=random.Random(920)
        for i in range(12):
            data=list(observations(points(i-6),((0,2,i+1),(3,3,-i)),i))
            rng.shuffle(data)
            if i%3==0:
                data.append(((100,100,100,100),123))
            for part in (data,data[:3]):
                a=solve(part,"direct")
                b=solve(part,"incremental")
                self.assertEqual((a["status"],a["coefficients"]),(b["status"],b["coefficients"]))

    def test_all_arms_controls(self):
        tasks=tuple(fixtures())
        for arm in ARMS:
            s=session(arm,sources(),tasks)
            result={r["task"]:r for r in s["records"]}
            self.assertEqual(sum(r["verification"]=="EVALUATION_MATCH" for r in result.values()),8)
            self.assertEqual(result["cubic-alias"]["verification"],"EVALUATION_MISMATCH")
            self.assertEqual(result["rank-deficient"]["verification"],"ABSTAIN")
            self.assertEqual(result["outside-grammar"]["verification"],"ABSTAIN")
            self.assertGreaterEqual(s["overhead_ns"],0)
            if arm in ("successful","obstruction"):
                self.assertFalse(result["transfer-a"]["fallback"])
                self.assertTrue(result["unrelated-square"]["fallback"])

    def test_holdout_isolation_and_forgery(self):
        task=next(iter(fixtures()))
        name,train,test=task
        with patch("scientia_x.axiom_obstruction_transfer_benchmark.acquire",
                   wraps=acquire) as a:
            first=session("obstruction",sources(),[task])
            second=session("obstruction",sources(),[(name,train,tuple((x,y+1) for x,y in test))])
            self.assertEqual(a.call_args.args,(sources(),"obstruction"))
            self.assertEqual(first["memory"],second["memory"])
            self.assertEqual(first["records"][0]["coefficients"],second["records"][0]["coefficients"])
            self.assertEqual(second["records"][0]["verification"],"EVALUATION_MISMATCH")
        r=solve(train,"direct")
        r["coefficients"][0]=str(int(r["coefficients"][0])+1)
        self.assertEqual(verify(r,train,test),"TRAINING_MISMATCH")
        r["keys"][0]=[99]
        with self.assertRaises(ValueError):
            verify(r,train,test)
        with self.assertRaises(ValueError):
            session("direct",sources(),[(name,train,train)])

    def test_budget_and_basis_scope(self):
        data=next(iter(fixtures()))[1]
        with patch("scientia_x.axiom_obstruction_transfer.CAP",1):
            for arm in ARMS:
                r=solve(data,arm)
                self.assertEqual(r["status"],"UNRESOLVED_BUDGET")
                self.assertIsNone(r["coefficients"])
        # A unique sparse fit does not certify uniqueness in the full language.
        data=observations(points()[:9],(),0)
        sparse=solve(data,"obstruction")
        full=solve(data,"direct")
        self.assertEqual(sparse["status"],"CONSISTENT")
        self.assertEqual(sparse["scope"],"declared_basis_only")
        self.assertEqual(full["status"],"AMBIGUOUS")
