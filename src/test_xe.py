"""Checks of xe.c (study 28). Run: python3 test_xe.py
1. On the DeepCoder-style language, xe.c gives the same plain search (lines executed, values kept, program) and
   the same exact search as oeg.c and oe.c.
2. In every vocabulary the C interpreter gives the Python interpreter's value or crash.
3. In every vocabulary the generated relations and the universal features computed in C equal an independent
   Python version, on the values of every line of random programs.
4. In every vocabulary every program the search returns fits the examples (Python interpreter) and has the
   reported length, and the exact search never finds a shorter program than its own certification allows.
5. The trees evaluated in C give LightGBM's raw score.
"""
import importlib
import random

import numpy as np

import vocab
import xe

NAMES = ("il", "st", "bv")


def _V(name):
    return importlib.import_module("voc_" + name)


def test_dc_parity():
    import voc_dc as V
    import oe
    import oeg
    import run25
    import run26
    oe.setup(); oeg.setup()
    E = xe.Engine(V)
    for i in range(30):
        t = run25.make_task(random.Random(7000 + i), 2 + i % 4, False, run26.SPEC)
        a = oeg.search(t, maxl=len(t["prog"]), max_exec=100000, perm=run25.order(2))
        b = E.search(t, maxl=len(t["prog"]), max_exec=100000, perm=run25.order(2))
        assert (a["exec"], a["prog"], a["values"]) == (b["exec"], b["prog"], b["values"])
        assert oe.exact(t, len(t["prog"]))["prog"] == E.exact(t, len(t["prog"]))["prog"]


def test_interpreters():
    for name in NAMES:
        V = _V(name)
        E = xe.Engine(V)
        rng = random.Random(11)
        for _ in range(5000):
            f = rng.randrange(len(V.FUNCS))
            args = [V.sample_inputs(rng, (t,))[0] for t in V.FUNCS[f][1]]
            assert E.apply(f, args) == V.apply(f, args), (name, V.NAMES[f], args)


def _codes(V, v, typ):
    return V.to_codes(v) if typ == "L" else v


def _u(x):
    return x & 0xFFFFFFFF


def _contig(p, s):
    return not p or any(s[i:i + len(p)] == p for i in range(len(s) - len(p) + 1))


def py_relations(V, task, vals, tv, fn):
    """The pool and the universal features in Python."""
    tt = task["out_type"]
    one = [f for f in range(len(V.FUNCS)) if len(V.FUNCS[f][1]) == 1]
    slots = [(None, "L", "L"), (None, "I", "I")] + [(f, V.FUNCS[f][2], "L") for f in one if V.FUNCS[f][1][0] == "L"] + \
            [(f, V.FUNCS[f][2], "I") for f in one if V.FUNCS[f][1][0] == "I"]
    pool, kinds = [], []
    for f, st, need in slots:
        tv_slot = None
        if tt == need:
            tv_slot = [y if f is None else V.apply(f, [y]) for y in task["outs"]]
            if any(x is None for x in tv_slot):
                tv_slot = None
        nk = 14 if st == "L" else 8
        for q in range(nk):
            kinds.append((f is None, (0 if st == "L" else 14) + q))
            needv = ("L" if q < 12 else "I") if st == "L" else ("L" if q < 2 else "I")
            if tv_slot is None or tv != needv:
                pool.append(-1.0)
                continue
            acc = 0.0
            for v, t in zip(vals, tv_slot):
                v = _codes(V, v, tv)
                t = _codes(V, t, st)
                if st == "L" and tv == "L":
                    h = [v == t, len(v) == len(t), sorted(v) == sorted(t), set(v) <= set(t), set(t) <= set(v), t[:len(v)] == v and len(v) <= len(t),
                         v[:len(t)] == t and len(t) <= len(v), len(v) <= len(t) and t[len(t) - len(v):] == v, len(t) <= len(v) and v[len(v) - len(t):] == t,
                         (sum(a == b for a, b in zip(v, t)) / max(len(v), len(t))) if max(len(v), len(t)) else 1.0, _contig(v, t), _contig(t, v)][q]
                elif st == "L":
                    h = [v in t, v == len(t)][q - 12]
                elif tv == "L":
                    h = [t in v, len(v) == t][q]
                else:
                    a, b = _u(v), _u(t)
                    h = [v == t, v < t, v > t, (a & ~b) == 0, (b & ~a) == 0, 1 - bin(a ^ b).count("1") / 32][q - 2]
                acc += float(h)
            pool.append(acc / len(vals))
    uni = []
    for k in range(22):
        tgt = [r for r, (is_t, kk) in zip(pool, kinds) if kk == k and is_t and r >= 0]
        oth = [r for r, (is_t, kk) in zip(pool, kinds) if kk == k and not is_t and r >= 0]
        uni += [tgt[0] if tgt else -1.0, max(oth) if oth else -1.0, (sum(oth) / len(oth)) if oth else -1.0]
    uni += [0.0 if tv == "L" else 1.0, 0.0 if tt == "L" else 1.0, (2.0 if len(V.FUNCS[fn][1]) == 2 else 1.0) if fn >= 0 else 0.0]
    return np.array(pool), np.array(uni)


def test_relations():
    for name in NAMES:
        V = _V(name)
        E = xe.Engine(V)
        rng = random.Random(12)
        n = 0
        for i in range(40):
            t = vocab.make_task(V, rng, 2 + i % 3)
            env = [vocab.run(V, t["prog"], t["sig"], ins) for ins in t["ins"]]
            for k, (f, _) in enumerate(t["prog"]):
                vals = [e[len(t["sig"]) + k] for e in env]
                typ = V.FUNCS[f][2]
                cp, cu = E.rel(vals, typ, t, f)
                c1 = E.rel_one(vals, typ, t)
                pp, pu = py_relations(V, t, vals, typ, f)
                assert np.array_equal(cp, c1), name
                assert np.abs(cp - pp).max() < 1e-5, (name, k, np.argmax(np.abs(cp - pp)))
                assert np.abs(cu - pu).max() < 1e-5, (name, k, np.argmax(np.abs(cu - pu)))
                n += 1
        assert n > 80, (name, n)


def test_programs():
    for name in NAMES:
        V = _V(name)
        E = xe.Engine(V)
        rng = random.Random(13)
        for i in range(30):
            L = 2 + i % 3
            t = vocab.make_task(V, rng, L)
            e = E.exact(t, L)
            assert e["prog"] is not None and len(e["prog"]) <= L and vocab.check(V, t, e["prog"])
            s = E.search(t, maxl=L, max_exec=200000, perm=vocab.order(V, 1))
            if s["prog"] is not None:
                assert vocab.check(V, t, s["prog"]) and len(s["prog"]) == s["lines"] and s["lines"] >= len(e["prog"])


def test_trees():
    import lightgbm as lgb
    for name in NAMES:
        V = _V(name)
        E = xe.Engine(V)
        for mode in ("pool", "uni"):
            E.set_mode(mode, fn=True)
            rng = random.Random(14)
            X, y = [], []
            for i in range(40):
                a, b, _ = E.trace(vocab.make_task(V, rng, 3 + i % 2), max_exec=50000)
                X.append(a); y.append(b)
            X, y = np.concatenate(X), np.concatenate(y)
            bst = lgb.train(dict(objective="binary", num_leaves=8, max_depth=3, verbose=-1, num_threads=1, seed=1, min_data_in_leaf=5), lgb.Dataset(X, y), num_boost_round=12)
            E.set_model(bst)
            worst = max(abs(E.score(x) - bst.predict(x.reshape(1, -1), raw_score=True)[0]) for x in X[:300])
            assert worst < 1e-5, (name, mode, worst)


def test_lazy_universal():
    """Computing only the comparison kinds the trees read changes nothing but the time."""
    import lightgbm as lgb
    for name in NAMES:
        V = _V(name)
        E = xe.Engine(V)
        E.set_mode("uni")
        rng = random.Random(15)
        X, y = [], []
        for i in range(40):
            a, b, _ = E.trace(vocab.make_task(V, rng, 3), max_exec=50000)
            X.append(a); y.append(b)
        X, y = np.concatenate(X), np.concatenate(y)
        bst = lgb.train(dict(objective="binary", num_leaves=4, max_depth=2, verbose=-1, num_threads=1, seed=1, min_data_in_leaf=5, feature_fraction=0.3),
                        lgb.Dataset(X, y), num_boost_round=4)
        E.set_model(bst)
        for i in range(10):
            t = vocab.make_task(V, rng, 3 + i % 2)
            E.set_lazy(False)
            a = E.search(t, model=True, maxl=len(t["prog"]), max_exec=100000)
            E.set_lazy(True)
            b = E.search(t, model=True, maxl=len(t["prog"]), max_exec=100000)
            assert (a["exec"], a["prog"], a["values"], a["scored"]) == (b["exec"], b["prog"], b["values"], b["scored"]), name
        E.set_lazy(False)


def test_time_limit():
    """Added during study 28's test: a search stops at its time limit even when it is rejecting candidates; the
    bit-vector tasks that hung and the slowest runs of the test so far are rerun with a 1-second limit."""
    import pickle
    import run28
    for voc, idxs in (("bv", (120, 181)), ("il", (0, 1)), ("st", (0, 1))):
        V = _V(voc)
        E = xe.Engine(V)
        ts = pickle.load(open(f"{run28.CACHE}/tasks28_{voc}_test28.pkl", "rb"))
        for i in idxs:
            r = E.search(ts[i], maxl=len(ts[i]["prog"]), time_limit=1.0, perm=vocab.order(V, 1))
            assert r["cpu"] < 1.3, (voc, i, r["cpu"])


if __name__ == "__main__":
    for nm, fn in list(globals().items()):
        if nm.startswith("test_"):
            fn()
            print("ok", nm)
