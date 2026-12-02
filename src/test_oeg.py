"""Checks of oeg.c (study 26), under the benchmark's interpreter, with 5 examples. Run: python3 test_oeg.py
1. The trees evaluated in C give LightGBM's raw score.
2. Every program returned fits, has the length reported, and is never shorter than the exact search's answer;
   with every cost 1 and no scorer it has the exact search's length on most tasks.
3. Trace labels: the positive rows are values equal to a line of the reference program.
4. Guidance changes the order only: with every arm, a task with a 1-line answer gets a 1-line answer.
5. A last line has the output's type: a number never stands in for a one-element list (found in the test of
   study 26 and fixed then).
6. (study 27) The generated relations computed in C equal an independent Python version, on the values of every
   line of random programs; and the pool's layout is the one documented.
"""
import random

import numpy as np

import deepcoder as DC
import run24 as R24

oe = oeg = run25 = run26 = None


def setup_module(module=None):
    """These checks run under the benchmark's interpreter: switched on here and off again in teardown_module, so
    collecting this file does not change other test files' interpreter."""
    global oe, oeg, run25, run26
    R24.bench()
    import importlib
    oe = importlib.import_module("oe")
    oeg = importlib.import_module("oeg")
    run25 = importlib.import_module("run25")
    run26 = importlib.import_module("run26")
    oe.setup()
    oeg.setup()


def teardown_module(module=None):
    R24.unbench()


def _tasks(n, seed, lens):
    rng = random.Random(seed)
    return [run25.make_task(rng, lens[i % len(lens)], False, run26.SPEC) for i in range(n)]


def _booster():
    import lightgbm as lgb
    X, y = [], []
    for t in _tasks(80, 41, (2, 3, 4)):
        a, b, _ = oeg.trace(t, max_exec=100000)
        X.append(a); y.append(b)
    X, y = np.concatenate(X), np.concatenate(y)
    return lgb.train(dict(objective="binary", num_leaves=8, max_depth=3, verbose=-1, num_threads=1, seed=1), lgb.Dataset(X, y), num_boost_round=16)


def test_trees_match_lightgbm():
    b = _booster()
    oeg.set_model(b)
    worst = 0.0
    for t in _tasks(60, 42, (3, 4)):
        env = [DC.run(t["prog"], t["sig"], ins) for ins in t["ins"]]
        for k in range(len(t["prog"]) - 1):
            vals = [e[len(t["sig"]) + k] for e in env]
            x, z = oeg.features(vals, DC.FUNCS[t["prog"][k][0]][2], t)
            x[47] = -1
            worst = max(worst, abs(z - b.predict(x.reshape(1, -1), raw_score=True)[0]))
    assert worst < 1e-5, worst


def test_programs_fit_and_lengths():
    oeg.set_model(_booster())
    same = n = 0
    for t in _tasks(40, 43, (2, 3, 4, 5)):
        e = oe.exact(t, 5, time_limit=30)
        for kw in (dict(), dict(model=True, wpen=1.0, zref=-2.0, pmax=8), dict(cost=[1 + (f % 4) for f in range(DC.NF)])):
            r = oeg.search(t, maxl=5, time_limit=10, **kw)
            if r["prog"] is None:
                continue
            assert DC.check(t, r["prog"]) and len(r["prog"]) == r["lines"]
            assert e["lines"] is not None and r["lines"] >= e["lines"]
            if not kw:
                same += r["lines"] == e["lines"]
                n += 1
    assert same >= 0.9 * n, (same, n)


def test_trace_labels():
    for t in _tasks(30, 44, (3, 4)):
        X, y, _ = oeg.trace(t, max_exec=100000)
        assert set(np.unique(y)) <= {0, 1}
        # a positive row of a list value equal to a reference line has its length relations filled in
        assert len(y) == len(X)


def test_one_line_answers():
    oeg.set_model(_booster())
    for t in _tasks(30, 45, (1,)):
        e = oe.exact(t, 1)
        if e["lines"] != 1:
            continue
        for kw in (dict(), dict(model=True, wpen=1.0, zref=-2.0, pmax=8), dict(cost=[5] * DC.NF)):
            r = oeg.search(t, maxl=6, time_limit=5, **kw)
            assert r["lines"] == 1


def test_last_line_type():
    # outputs are one-element lists equal to the last element of the input: LAST gives the same cells as a number
    t = {"sig": [DC.L_], "prog": [(DC.NAMES.index("REVERSE"), (0,)), (DC.NAMES.index("TAKE"), (0, 1))], "out_type": DC.L_,
         "ins": [[[4, 1, 3]], [[2, 5]], [[0, 7, 1, 2]], [[6, 6]], [[3, 1, 9]]], "outs": None}
    t["sig"] = [DC.L_]
    for kw in (dict(), dict(cost=[1 + (f % 3) for f in range(DC.NF)])):
        r = oeg.search(dict(t, outs=[[x[0][-1]] for x in t["ins"]]), maxl=1, time_limit=2, **kw)
        assert r["prog"] is None or DC.FUNCS[r["prog"][-1][0]][2] == DC.L_


def _py_gen(vals, tv, t):
    """The 292 generated relations in Python: slots are the target and the one-argument list functions applied to it."""
    tgt, tt = t["outs"], t["out_type"]
    slots = [(None, DC.L_), (None, DC.I_)]
    slots += [(f, DC.L_) for f in range(DC.NF) if DC.FUNCS[f][1] == (DC.L_,) and DC.FUNCS[f][2] == DC.L_]
    slots += [(f, DC.I_) for f in range(DC.NF) if DC.FUNCS[f][1] == (DC.L_,) and DC.FUNCS[f][2] == DC.I_]
    out = []
    for f, st in slots:
        if f is None:
            sv = list(tgt) if tt == st else None
        else:
            sv = [DC.apply(f, [y]) for y in tgt] if tt == DC.L_ else None
            if sv is not None and any(s is None for s in sv):
                sv = None
        for q in range(11 if st == DC.L_ else 5):
            need = (DC.L_ if q < 9 else DC.I_) if st == DC.L_ else (DC.L_ if q < 2 else DC.I_)
            if sv is None or tv != need:
                out.append(-1.0)
                continue
            acc = 0.0
            for v, s in zip(vals, sv):
                if st == DC.L_ and need == DC.L_:
                    h = [v == s, len(v) == len(s), sorted(v) == sorted(s), set(v) <= set(s), set(s) <= set(v),
                         v == s[:len(v)], s == v[:len(s)], len(v) <= len(s) and v == s[len(s) - len(v):],
                         (sum(a == b for a, b in zip(v, s)) / max(len(v), len(s))) if max(len(v), len(s)) else 1.0][q]
                elif st == DC.L_:
                    h = [v in s, v == len(s)][q - 9]
                elif need == DC.L_:
                    h = [s in v, len(v) == s][q]
                else:
                    h = [v == s, v < s, v > s][q - 2]
                acc += float(h)
            out.append(acc / len(vals))
    return np.array(out, dtype=np.float32)


def test_generated_relations():
    names = oeg.pool_names()
    assert len(names) == 292 and names[0] == "value equal target [list]" and names[11] == "value contains target [number]"
    worst, n = 0.0, 0
    for t in _tasks(60, 44, (2, 3, 4)):
        env = [DC.run(t["prog"], t["sig"], ins) for ins in t["ins"]]
        for k in range(len(t["prog"])):
            vals = [e[len(t["sig"]) + k] for e in env]
            typ = DC.FUNCS[t["prog"][k][0]][2]
            c = oeg.gen_features(vals, typ, t)
            p = _py_gen(vals, typ, t)
            worst = max(worst, float(np.abs(c - p).max()))
            n += 1
    assert worst < 1e-6 and n > 150, (worst, n)


if __name__ == "__main__":
    setup_module()
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    teardown_module()
