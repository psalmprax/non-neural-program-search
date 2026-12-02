"""Checks of oe.c (study 25), under the benchmark's interpreter. Run: python3 test_oe.py
1. The C interpreter gives deepcoder.py's value or crash for every function on random arguments.
2. The exact search returns programs that fit, never longer than the reference program, of the same length for
   every order of the functions; and no program shorter than its answer is found by a long engine3 search.
3. The bottom-up search returns programs that fit, of the length it reports, never shorter than the exact one.
4. Counting (mode C) on certified tasks: the reference program's values are among the fits it counts.
"""
import random

import numpy as np

import deepcoder as DC
import engine3 as E3
import run24 as R24

oe = oeg = run25 = run26 = None


def setup_module(module=None):
    """These checks run under the benchmark's interpreter: switched on here and off again in teardown_module, so
    collecting this file does not change other test files' interpreter."""
    global oe, oeg, run25, run26
    R24.bench()
    import importlib
    oe = importlib.import_module("oe")
    oe.setup()


def teardown_module(module=None):
    R24.unbench()


def _tasks(n, seed, lens=(1, 2, 3, 4)):
    return [R24.make_dataset(1, seed + i, (lens[i % len(lens)],), "bench")[0] for i in range(n)]


def test_interpreter_parity():
    rng = random.Random(11)
    bad = 0
    for f in range(DC.NF):
        for _ in range(1500):
            args = []
            for t in DC.FUNCS[f][1]:
                if t == DC.L_:
                    r = rng.choice([2, 5, 10, 25, 50])
                    args.append([rng.randint(-r, r) for _ in range(rng.randint(0, 5))])
                else:
                    args.append(rng.randint(-50, 50) if rng.random() < 0.5 else rng.randint(-6, 6))
            bad += DC.apply(f, args) != oe.apply(f, args)
    assert bad == 0, bad


def test_exact_shortest():
    tasks = _tasks(40, 7100)
    for i, t in enumerate(tasks):
        L = len(t["prog"])
        r = oe.exact(t, L)
        assert r["prog"] is not None and r["lines"] <= L and DC.check(t, r["prog"])
        r2 = oe.exact(t, L, perm=random.Random(i).sample(range(DC.NF), DC.NF))
        assert r2["lines"] == r["lines"]
        if r["lines"] >= 2:                       # nothing shorter: engine3, uniform guide, 30,000 candidates, at most lines - 1
            old = DC.MAXT
            DC.MAXT = r["lines"] - 1
            try:
                e = E3.search(t, np.ones((5, DC.NF)), 30000, live=True, commute=True)
            finally:
                DC.MAXT = old
            assert e["prog"] is None


def test_bottomup():
    tasks = _tasks(40, 7200, (2, 3, 4, 5))
    worse = 0
    for t in tasks:
        b = oe.bottomup(t, 5, time_limit=5)
        e = oe.exact(t, 5, time_limit=20)
        if b["prog"] is not None:
            assert DC.check(t, b["prog"]) and len(b["prog"]) == b["lines"]
            assert e["lines"] is not None and b["lines"] >= e["lines"]
        worse += b["lines"] != e["lines"]
    print(f"   bottom-up longer than (or missing) the exact search's answer on {worse} of 40 tasks")


def test_count_sees_reference():
    import run25
    rng = random.Random(3)
    seen = n = 0
    while n < 15:
        t = run25.make_task(rng, 3, False)
        if not run25.certified(t, 3):
            continue
        fr = R24.fresh_inputs(t, 99 + n)
        r = oe.exact(t, 3, fresh=fr, count=True)
        assert not r["stopped"] and r["lines"] == 3 and r["distinct"] >= 1
        seen += r["ref_seen"]
        n += 1
    assert seen == n


if __name__ == "__main__":
    setup_module()
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    teardown_module()
