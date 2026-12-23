"""Opt-in local kernel tuning. Check scalar parity before timing any plan."""
from __future__ import annotations

import hashlib
import platform
from statistics import median
import time

import numpy as np

from .proposers import evaluate_expression
from .witness_kernel import CUDA_PLANS, first_failure, _CPU, _CUDA
from .witness_search import _inputs


def tune(problem, *, cuda=False, repeats=9):
    """Calibrate on even rows, independently report odd-row timings.

    All plans include the host result, allocations and transfers. Compare
    initial populations on a single row and a static suffix. Return no cached or cross-device authority.
    """
    if type(repeats) is not int or not 3 <= repeats <= 101:
        raise ValueError("expected 3..101 repetitions")
    space, rows, goals, digest = _inputs(problem)
    if len(goals) < 2:
        raise ValueError("need separate tuning and timing examples")
    plans = ("numpy", "cpu-O2", "cpu-O3") + (CUDA_PLANS if cuda else ())
    device = None
    if cuda:
        import cupy as cp
        info = cp.cuda.runtime.getDeviceProperties(cp.cuda.Device().id)
        device = {"name": str(info["name"]), "cupy": cp.__version__,
                  "runtime": cp.cuda.runtime.runtimeGetVersion(),
                  "driver": cp.cuda.runtime.driverGetVersion()}
    cases = []
    for i, row in enumerate(rows):
        ref = np.array([evaluate_expression(t, problem.train_x[i]) == goals[i] for t in space.trees])
        cases.append((space.words, row, int(goals[i]), ref))
    # Compile/warm first, including startup cost in the report. Odd-row
    # correctness and performance have no role in picking the schedule.
    def chunks(group):
        # Reference labels are built with scalar evaluation, including all
        # rows after an early failure. A first failure is one-based.
        batch = np.stack([case[1] for case in group])
        y = np.array([case[2] for case in group], dtype=np.int64)
        failed = np.stack([~case[3] for case in group])
        expected = np.where(failed.any(axis=0), failed.argmax(axis=0)+1, 0)
        return space.words, batch, y, expected

    warmup = {}
    for plan in plans:
        words, x, y, ref = chunks(cases[:1])
        start = time.perf_counter_ns()
        actual = first_failure(words, x, y, plan)
        warmup[plan] = time.perf_counter_ns() - start
        if not np.array_equal(ref, actual):
            raise ArithmeticError(f"warmup mismatch for {plan}")

    def measure(examples):
        samples = {p: [] for p in plans}
        for e, (words, x, y, ref) in enumerate(examples):
            for j in range(repeats):
                k = (j+e) % len(plans)
                for plan in plans[k:] + plans[:k]:
                    start = time.perf_counter_ns()
                    keep = first_failure(words, x, y, plan)
                    elapsed = time.perf_counter_ns() - start
                    if not np.array_equal(ref, keep):
                        raise ArithmeticError(f"screen mismatch for {plan}")
                    samples[plan].append(elapsed)
        return {p: {"median_ns": median(v), "p90_ns": int(np.percentile(v, 90)), "n": len(v)}
                for p, v in samples.items()}

    calibration = measure([chunks([c]) for c in cases[::2]])
    selected = min(plans, key=lambda p: calibration[p]["median_ns"])
    tested = measure([chunks([c]) for c in cases[1::2]])
    suffix = measure([chunks(cases[1::2])])
    return {"selected": selected, "selection": "minimum even-row median host ns",
            "suffix_evaluation": suffix, "calibration": calibration, "evaluation": tested, "first_call_ns": warmup,
            "problem": digest, "programs": len(space.trees), "cuda": device,
            "platform": platform.platform(), "python": platform.python_version(),
            "numpy": np.__version__, "kernel_sha256": hashlib.sha256(
                (_CPU + _CUDA).encode()).hexdigest()}
