"""Contract, interference, parity and ambiguity checks. Requires only NumPy on the Python path."""
from dataclasses import replace
from hashlib import sha256
import itertools
import os
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from scientia_x import DiscoveryProblem
from scientia_x.proposers import evaluate_expression
from scientia_x import witness_kernel as kernel
from scientia_x.witness_memory import Memory, keys, transition
from scientia_x.witness_search import (
    _grid, _inputs, challenge, design_probe, search, teach, verify,
)
from scientia_x.witness_order import BinaryIndex
from scientia_x.witness_tuning import tune


def identity(xs=(0, 1)):
    return DiscoveryProblem("demo", ("x",), tuple({"x": x} for x in xs), xs)


class SearchTests(unittest.TestCase):
    def test_receipt_replays_and_detects_substitution(self):
        p = identity()
        r = search(p).receipt
        self.assertIn(("var", "x"), verify(p, r))
        for bad in (replace(r, witnesses=(False,)+r.witnesses[1:]),
                    replace(r, witnesses=(17,)+r.witnesses[1:]),
                    replace(r, witnesses=r.witnesses[:-1]),
                    replace(r, order=(1, 1)), replace(r, order=(0,)),
                    replace(r, checks=r.checks+1), replace(r, complete=False)):
            with self.assertRaises(ValueError):
                verify(p, bad)
        with self.assertRaises(ValueError):
            verify(identity((0, 2)), r)

    def test_wrong_kernel_cannot_certify(self):
        p = identity()
        with patch("scientia_x.witness_search.screen",
                   side_effect=lambda w, *a: np.zeros(len(w), dtype=bool)):
            bad = search(p).receipt
        with self.assertRaises(ValueError):
            verify(p, bad)

    def test_budget_and_contradiction(self):
        p = identity()
        r = search(p).receipt
        for limit in (0, len(r.witnesses)-1, r.checks-1):
            partial = search(p, max_checks=limit).receipt
            self.assertLessEqual(partial.checks, limit)
            self.assertFalse(partial.complete)
            with self.assertRaises(ValueError):
                challenge(p, partial)
        self.assertEqual(search(p, max_checks=r.checks).receipt, r)
        impossible = replace(p, train_x=({"x": 1}, {"x": 1}))
        self.assertEqual(challenge(impossible, search(impossible).receipt)["status"], "NO_FIT")
        out = replace(p, train_y=(2**40, 1))
        early = search(out).receipt
        self.assertEqual(early.order, (0,))
        self.assertEqual(verify(out, early), ())

    def test_program_aliases_and_domain_restrictions(self):
        p = identity()
        r = search(p).receipt
        self.assertEqual(challenge(p, r)["predictions"], (2, 4))
        probe = design_probe(p, r)
        self.assertEqual(probe["classes"], 3)
        with self.assertRaises(ArithmeticError):
            design_probe(p, r, backend=lambda a, d: ((1, 0),)*len(a))
        candidate = design_probe(p, r, backend=lambda a, d: ((3, 3), (3, 3), (1, 0), (1, 0)))
        self.assertEqual(candidate["input"], probe["input"])
        self.assertEqual(probe["partitions"], [(2, 1), (4, 1), (8, 1)])
        self.assertEqual(probe["input"], {"x": 2})
        limited = design_probe(p, r, allowed=[{"x": 0}, {"x": 1}])
        self.assertEqual(limited["status"], "NO_SEPARATING_PROBE")
        self.assertEqual(design_probe(p, r, max_trees=1)["status"], "UNRESOLVED")
        for y in (2, 4, 8):
            richer = replace(identity((0, 1, 2)), train_y=(0, 1, y))
            self.assertEqual(design_probe(richer, search(richer).receipt)["status"],
                             "ONE_POLYNOMIAL_IN_GRAMMAR")

    def test_all_plans_and_policies_preserve_all_fits(self):
        p = DiscoveryProblem("square", ("x", "z"),
                             tuple({"x": i, "z": j} for i,j in itertools.product(range(-2,3), repeat=2)),
                             tuple(i*i+j for i,j in itertools.product(range(-2,3), repeat=2)))
        space, *_ = _inputs(p)
        truth = tuple(t for t in space.trees if all(evaluate_expression(t, x) == y
                      for x, y in zip(p.train_x, p.train_y)))
        self.assertGreater(len(truth), 0)
        m = Memory.empty()
        for i in range(8):
            self.assertEqual(teach(m, p, mode="uniform", seed=i, prefix=i%3),
                             teach(m.fork(), p, mode="ucb", seed=i, prefix=i%3))
        original = m.snapshot()
        for name in ("predict", "bandit", "magnitude", "input", "diversity", "random"):
            guided = name in ("predict", "bandit")
            r = search(p, policy=name, memory=m, adapt=guided)
            self.assertEqual(search(p, policy=name, memory=m, adapt=guided, fuse=True), r)
            self.assertEqual(r.writes, 3 if guided else 0)
            self.assertEqual(verify(p, r.receipt), truth)
        self.assertEqual(m.snapshot(), original)

    def test_invalid_inputs(self):
        for bad in (identity((0.5, 1)), identity((1, 1025)), identity((1,)*257)):
            with self.assertRaises(ValueError):
                search(bad)
        for kwargs in ({"max_checks": True}, {"decisions": -1}, {"plan": "unknown"},
                       {"policy": "predict"}, {"policy": "input", "adapt": True}):
            with self.assertRaises(ValueError):
                search(identity(), **kwargs)
        for bad in ([{"x": 0.1}], [{"z": 1}], [{"x": True}], [{"x": -1025}]):
            with self.assertRaises(ValueError):
                design_probe(identity(), search(identity()).receipt, allowed=bad)
        self.assertEqual(len(list(_grid(tuple("abcdefgh")))), 165)

    def test_exact_duplicate_features_have_input_order_score_ties(self):
        # Simulate the ULP discrepancy seen between matrix-kernel lanes on
        # different BLAS hosts. Equality of feature vectors, NOT an arbitrary
        # score tolerance, determines which rows have the same forecast.
        m = Memory.empty()
        batch = np.zeros((4, 96))
        batch[0, 0] = batch[2, 0] = 1.
        batch[2, 1] = -0.  # Equal coordinates, different IEEE-754 sign bit.
        batch[1, 1] = 1.
        batch[3, 0] = np.nextafter(1., 2.)
        scores = np.array([1., 0.5, np.nextafter(1., 2.), np.nextafter(1., 2.)])
        predictions = np.zeros((4, 5))
        predictions[:, 4] = scores
        with patch.object(m, "predict", return_value=predictions):
            result = m.scores(batch, np.ones(4), bandit=True)
        self.assertEqual(result[0], result[2])
        self.assertEqual(int(np.argmax(result[:3])), 0)
        # Even a one-ULP score advantage belongs to a distinct feature row.
        self.assertEqual(result[3], scores[3])
        self.assertGreater(result[3], result[0])
        self.assertEqual(int(np.argmax(result)), 3)

    def test_fixed_memory_matches_batch_ridge(self):
        rng = np.random.default_rng(42)
        X = rng.normal(size=(125, 96))
        X /= np.linalg.norm(X, axis=1, keepdims=True)
        m = Memory.empty()
        labels = []
        for key in X:
            b = rng.integers(1, 101, 4)
            a = rng.integers(0, b+1)
            m.observe(key, b, a)
            labels.append(np.r_[transition(b, a), np.log1p(b.sum())-np.log1p(a.sum())])
        expected = np.linalg.solve(0.1*np.eye(96)+X.T@X, X.T@labels)
        np.testing.assert_allclose(m.weights, expected, atol=1e-10)
        self.assertEqual(m.nbytes, 77568)
        raw, pin = m.snapshot()
        copy = Memory.restore(raw, expected_digest=pin)
        self.assertEqual(copy.snapshot(), (raw, pin))
        with self.assertRaises(ValueError):
            Memory.restore(raw[:-1]+bytes([raw[-1] ^ 1]), expected_digest=pin)
        bad = raw[:16]+np.zeros((96, 96), dtype="<f8").tobytes()+raw[16+96*96*8:]
        with self.assertRaises(ValueError):
            Memory.restore(bad, expected_digest=sha256(bad).hexdigest())

    def test_snapshot_replay_and_invalid_writes(self):
        m = Memory.empty()
        p = identity()
        teach(m, p, mode="ucb", seed=3)
        raw, pin = m.snapshot()
        r = search(p, policy="predict", memory=m, adapt=True)
        self.assertEqual(r, search(p, policy="predict", memory=Memory.restore(
            raw, expected_digest=pin), adapt=True))
        before = np.ones(4)
        for key in (np.zeros(96), np.full(96, np.inf)):
            with self.assertRaises(ValueError):
                m.observe(key, before, before)
        self.assertEqual(m.snapshot(), (raw, pin))

    def test_representation_alias_is_not_a_proof(self):
        # The row summary deliberately discards coordinate names. Swapping
        # two columns can keep the key identical despite different programs.
        q = keys(np.array([[1, 3], [3, 1]]), np.array([3,3]), np.ones(4))
        np.testing.assert_array_equal(q[0], q[1])
        p = DiscoveryProblem("alias", ("a", "b"), ({"a":1, "b":3}, {"a":3, "b":1}), (3,3))
        fits = verify(p, search(p, policy="predict", memory=Memory.empty()).receipt)
        self.assertNotIn(("var", "b"), fits)
        self.assertIn(("mul", ("var","a"), ("var","b")), fits)


class OrderTests(unittest.TestCase):
    def test_exact_cost_including_duplicate_and_no_fit(self):
        index = BinaryIndex(("x",))
        for ys in ((0, 1, 0, 1), (0, 1, 2, 1), (3, 5, 3, 5), (1, 0, 1, 0)):
            p = replace(identity((0, 1, 0, 1)), train_y=ys)
            receipt = index.solve(p).receipt
            self.assertEqual(verify(p, receipt), verify(p, search(p).receipt))
            costs = []
            for order in itertools.permutations(range(4)):
                total = 0
                for tree in _inputs(p)[0].trees:
                    for i in order:
                        total += 1
                        if evaluate_expression(tree, p.train_x[i]) != ys[i]:
                            break
                costs.append(total)
            self.assertEqual(receipt.checks, min(costs))

    def test_binary_boundaries(self):
        with self.assertRaises(ValueError):
            BinaryIndex(("a", "b", "c", "d"))
        with self.assertRaises(ValueError):
            BinaryIndex(("x",)).solve(identity((0, 2)))
        with self.assertRaises(ValueError):
            BinaryIndex(("x",)).solve(replace(identity((0,)*11), train_y=tuple(range(11))))
        self.assertEqual(BinaryIndex(("a", "b", "c")).build_checks, 15648)


class KernelTests(unittest.TestCase):
    def parity(self, plans):
        for d in (1, 2, 5, 8):
            names = tuple("abcdefgh"[:d])
            values = (-1024, 1024, 0, 1, -1, 31, 7, -9)
            x = tuple(dict(zip(names, values[i:]+values[:i])) for i in range(8))
            p = DiscoveryProblem("edge", names, x, (0, 1, -1, 31, 7, -9, 2**30, -(2**30)))
            space, rows, y, _ = _inputs(p)
            for plan in plans:
                self.assertEqual(search(p, plan=plan, fuse=True), search(p, plan=plan))
                expanded = np.tile(rows[0], (256, 1))
                goals = np.full(256, rows[0, 0], dtype=np.int64)
                goals[-1] += 1
                late = kernel.first_failure(np.zeros(1, np.uint32), expanded, goals, plan)
                self.assertEqual(late.tolist(), [256])
            for i, row in enumerate(rows):
                ref = np.array([evaluate_expression(t, x[i]) == y[i] for t in space.trees])
                for plan in plans:
                    keep = kernel.screen(space.words, row, int(y[i]), plan)
                    np.testing.assert_array_equal(keep, ref)

    def test_numpy(self):
        self.parity(("numpy",))

    @unittest.skipUnless(shutil.which("cc") and os.name == "posix", "requires cc")
    def test_cpu_and_tuning(self):
        self.parity(("cpu-O2", "cpu-O3"))
        results = tune(identity((0, 1, 2)), repeats=3)
        self.assertIn(results["selected"], results["evaluation"])
        self.assertIsNone(results["cuda"])

    @unittest.skipUnless(os.environ.get("WITNESS_TEST_CUDA") == "1", "requires CuPy and GPU")
    def test_cuda(self):
        self.parity(kernel.CUDA_PLANS)

    @unittest.skipUnless(shutil.which("c++"), "requires c++")
    def test_cuda_indexing_on_host(self):
        # Host simulation of grid coverage and tail writes, not a CUDA build.
        prefix = """
#define __global__
#define __device__
#define __forceinline__ inline
struct Dim {unsigned int x;};
Dim blockIdx, threadIdx, blockDim;
"""
        main = """
int main() {
    U p[2050] = {};
    I row[16] = {};
    I goals[1] = {1};
    for (U b : {64u,128u,256u}) {
        blockDim.x = b;
        for (U n : {1u,63u,64u,65u,255u,257u,1023u,1025u,2049u}) {
            unsigned short out[2050] = {};
            for (blockIdx.x = 0; blockIdx.x < (n+b*ITEMS-1)/(b*ITEMS); ++blockIdx.x)
                for (threadIdx.x = 0; threadIdx.x < b; ++threadIdx.x)
                    screen(p, row, goals, out, n, 1);
            for (U i=0; i<2050; ++i) if (out[i] != (i<n)) return 1;
        }
    }
    return 0;
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            for items in (1, 4):
                subprocess.run(["c++", "-std=c++11", "-include", "initializer_list", "-x", "c++",
                                f"-DITEMS={items}", "-", "-o", "check"], cwd=tmp,
                               input=prefix+kernel._CUDA+main, text=True, check=True)
                subprocess.run(["./check"], cwd=tmp, check=True)


if __name__ == "__main__":
    unittest.main()
