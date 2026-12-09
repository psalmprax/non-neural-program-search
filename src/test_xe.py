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
import ctypes
import os
import random

import numpy as np
import pytest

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


def _time_limit(voc, idxs):
    """Added during study 28's test: a search stops at its time limit even when it is rejecting candidates; the
    bit-vector tasks that hung and the slowest runs of the test so far are rerun with a 1-second limit. The task
    files are not in the repository (run28.py tasks makes them); without one the test is skipped and says so."""
    import pickle
    import run28
    f = f"{run28.CACHE}/tasks28_{voc}_test28.pkl"
    if not os.path.exists(f):
        pytest.skip(f"study 28 test tasks are kept outside the repository: no tasks28_{voc}_test28.pkl in NNPS_CACHE20")
    V = _V(voc)
    E = xe.Engine(V)
    ts = pickle.load(open(f, "rb"))
    for i in idxs:
        r = E.search(ts[i], maxl=len(ts[i]["prog"]), time_limit=1.0, perm=vocab.order(V, 1))
        assert r["cpu"] < 1.3, (voc, i, r["cpu"])


def test_time_limit_bit_vectors():
    _time_limit("bv", (120, 181))


def test_time_limit_integer_lists():
    _time_limit("il", (0, 1))


def test_time_limit_strings():
    _time_limit("st", (0, 1))


def test_pair_filter():
    """Study 29: the pair filters (pairs that g_try would reject unrun are not looked at, or are skipped before the
    union of their lines is built) change nothing but the time: same candidates run, same values, same program,
    with and without a scorer. With alternation (whose turns count the pairs looked at) a run repeats exactly."""
    import lightgbm as lgb
    for name in NAMES:
        V = _V(name)
        E = xe.Engine(V)
        E.set_mode("uni")
        rng = random.Random(16)
        X, y = [], []
        for i in range(30):
            a, b, _ = E.trace(vocab.make_task(V, rng, 3), max_exec=50000)
            X.append(a); y.append(b)
        bst = lgb.train(dict(objective="binary", num_leaves=8, max_depth=3, verbose=-1, num_threads=1, seed=1, min_data_in_leaf=5),
                        lgb.Dataset(np.concatenate(X), np.concatenate(y)), num_boost_round=8)
        E.set_model(bst)
        skipped = 0
        for i in range(16):
            L = 3 + i % 4
            t = vocab.make_task(V, rng, L)
            for model, alt in ((False, False), (True, False), (True, True)):
                out = []
                E.set_alt(alt)
                for on in ((1, 1) if alt else (0, 1)):          # with alternation the turns count looked-at pairs: run twice
                    E.lib.xe_set_pairfilter(on)
                    r = E.search(t, model=model, maxl=L, max_exec=300000, perm=vocab.order(V, 1 + i % 3))
                    out.append((r["exec"], r["prog"], r["values"], r["scored"], r["cheaper_dropped"]))
                    skipped += on * (r["room_skipped"] + r["fast_skipped"])
                E.lib.xe_set_pairfilter(1)
                E.set_alt(False)
                assert out[0] == out[1], (name, i, model, alt, out)
        assert skipped > 0, name


def test_alternation():
    """Study 29: alternating the plain and the scored order over one value store finds only programs that fit, and
    without a scorer it is the plain search."""
    import lightgbm as lgb
    for name in NAMES:
        V = _V(name)
        E = xe.Engine(V)
        E.set_mode("uni")
        rng = random.Random(17)
        X, y = [], []
        for i in range(30):
            a, b, _ = E.trace(vocab.make_task(V, rng, 3), max_exec=50000)
            X.append(a); y.append(b)
        bst = lgb.train(dict(objective="binary", num_leaves=8, max_depth=3, verbose=-1, num_threads=1, seed=1, min_data_in_leaf=5),
                        lgb.Dataset(np.concatenate(X), np.concatenate(y)), num_boost_round=8)
        E.set_model(bst)
        found = 0
        for i in range(20):
            L = 2 + i % 3
            t = vocab.make_task(V, rng, L)
            E.set_alt(False)
            plain = E.search(t, maxl=L, max_exec=200000)
            E.set_alt(True)
            same = E.search(t, maxl=L, max_exec=200000)
            alt = E.search(t, model=True, maxl=L, max_exec=200000)
            E.set_alt(False)
            assert (plain["exec"], plain["prog"]) == (same["exec"], same["prog"]), name
            if alt["prog"] is not None:
                found += 1
                assert vocab.check(V, t, alt["prog"]) and len(alt["prog"]) == alt["lines"] <= L, (name, i)
        assert found >= 10, (name, found)
        # alternation uses both orders: on longer tasks the two threads take turns, and a run repeats exactly
        E.set_alt(True)
        sw = 0
        for i in range(6):
            t = vocab.make_task(V, rng, 5)
            a = E.search(t, model=True, maxl=5, max_exec=400000)
            b = E.search(t, model=True, maxl=5, max_exec=400000)
            assert (a["exec"], a["prog"], a["values"], a["switches"]) == (b["exec"], b["prog"], b["values"], b["switches"]), name
            sw += a["switches"]
        E.set_alt(False)
        assert sw > 0, name


def test_fixed_feature():
    """Study 29: trees with a feature that is constant in a search (the vocabulary label) give the same score
    when that feature's splits are resolved before loading."""
    import lightgbm as lgb
    V = _V("il")
    E = xe.Engine(V)
    E.set_mode("uni")
    rng = random.Random(18)
    X, y = [], []
    for i in range(40):
        a, b, _ = E.trace(vocab.make_task(V, rng, 3), max_exec=50000)
        X.append(a); y.append(b)
    X, y = np.concatenate(X), np.concatenate(y)
    lab = np.arange(len(X)) % 3
    y2 = np.where(lab == 1, 1 - y, y)                   # the label matters, so the trees split on it
    Xl = np.hstack([X, lab[:, None].astype(np.float32)])
    bst = lgb.train(dict(objective="binary", num_leaves=8, max_depth=3, verbose=-1, num_threads=1, seed=1, min_data_in_leaf=5), lgb.Dataset(Xl, y2), num_boost_round=12)
    assert E.nuni in {int(f) for f in np.nonzero(bst.feature_importance("split"))[0]}
    for v in (0, 1, 2):
        E.set_model(bst, fixed={E.nuni: float(v)})
        worst = max(abs(E.score(x) - bst.predict(np.append(x, v).reshape(1, -1), raw_score=True)[0]) for x in X[:200])
        assert worst < 1e-5, (v, worst)


def test_copies():
    """Study 29: with copies of values found again with other lines (store modes 1-3), every program found fits and
    is rebuilt with the copies' own derivations; mode 0 is study 28's store."""
    for name in NAMES:
        V = _V(name)
        E = xe.Engine(V)
        rng = random.Random(19)
        found = 0
        for i in range(24):
            L = 3 + i % 3
            t = vocab.make_task(V, rng, L)
            E.set_dupl(0)
            a = E.search(t, maxl=L, max_exec=300000, perm=vocab.order(V, 1))
            b = E.search(t, maxl=L, max_exec=300000, perm=vocab.order(V, 1))
            assert (a["exec"], a["prog"], a["copies"]) == (b["exec"], b["prog"], 0), name
            for d in (1, 2, 3):
                E.set_dupl(d)
                r = E.search(t, maxl=L, max_exec=300000, perm=vocab.order(V, 1 + i % 3))
                if r["prog"] is not None:
                    found += 1
                    assert vocab.check(V, t, r["prog"]) and len(r["prog"]) == r["lines"] <= L, (name, i, d)
            E.set_dupl(0)
        assert found >= 30, (name, found)


def test_errors():
    """Engine hardening: bad arguments, the cap on stored values and running out of memory come back as errors
    in the result (no abort), and the next search works."""
    import subprocess
    import sys as _sys
    V = _V("il")
    E = xe.Engine(V)
    rng = random.Random(20)
    t = vocab.make_task(V, rng, 6)
    E.lib.xe_set_max_values(20000)
    r = E.search(t, maxl=6, max_exec=5000000)
    E.lib.xe_set_max_values(0)
    assert r["value_cap_hit"] and r["values"] <= 20001 and r["error"] is None, r
    nin, types, cells, tt, tgt, nex = E.arrays(t)
    out, cpu = (ctypes.c_longlong * 64)(), ctypes.c_double()
    q = E.lib.xe_search(3, types, cells, tt, tgt, nex, 6, E._costs(None), 0, 1.0, -2.0, 8, 1000, 0.0, E._perm(None), 0, None, None, None, None,
                        0, 0, 1, out, ctypes.byref(cpu))
    assert q == -3 and out[56] == 2
    # out of memory, in a child process with a small address-space limit: an error, then a normal search
    code = ("import resource, random, sys; sys.path.insert(0, %r); import xe, vocab, voc_il as V; E = xe.Engine(V); "
            "rng = random.Random(21); t = vocab.make_task(V, rng, 6); t = dict(t, outs=[[rng.randrange(-9000, 9000) for _ in range(7)] for _ in t['outs']], out_type='L'); "
            "hard = resource.getrlimit(resource.RLIMIT_AS)[1]; "
            "vm = [int(l.split()[1]) for l in open('/proc/self/status') if l.startswith('VmSize')][0] * 1024; "
            "lim = vm + 300 * 2**20; resource.setrlimit(resource.RLIMIT_AS, (lim, hard)); "
            "r = E.search(t, maxl=6, max_exec=10**10, time_limit=200.0); print(r['error']); "
            "resource.setrlimit(resource.RLIMIT_AS, (hard, hard)); "
            "s = E.search(t, maxl=4, max_exec=100000); print(s['error'], s['exec'] > 0)") % os.path.dirname(os.path.abspath(__file__))
    res = subprocess.run([_sys.executable, "-c", code], capture_output=True, text=True, timeout=400)
    assert res.returncode == 0 and res.stdout.split() == ["out", "of", "memory", "None", "True"], (res.stdout, res.stderr[-500:])


def test_reentrant():
    """Engine hardening: the reentrant build (state in contexts reached through thread-local pointers) does what
    the default build does, with contexts switched in one thread and with searches in two threads at once."""
    import threading
    import lightgbm as lgb
    V = _V("st")
    S, R = xe.Engine(V), xe.Engine(V, reentrant=True)
    S.set_mode("uni")
    rng = random.Random(22)
    X, y = [], []
    for i in range(30):
        a, b, _ = S.trace(vocab.make_task(V, rng, 3), max_exec=50000)
        X.append(a); y.append(b)
    bst = lgb.train(dict(objective="binary", num_leaves=8, max_depth=3, verbose=-1, num_threads=1, seed=1, min_data_in_leaf=5),
                    lgb.Dataset(np.concatenate(X), np.concatenate(y)), num_boost_round=8)
    S.set_model(bst)
    tasks = [vocab.make_task(V, rng, 4 + i % 2) for i in range(8)]
    kinds = [(False, False), (True, False), (True, True)]

    def run(E, t, model, alt):
        E.set_alt(alt)
        r = E.search(t, model=model, maxl=len(t["prog"]), max_exec=200000, perm=vocab.order(V, 1))
        E.set_alt(False)
        return (r["exec"], r["prog"], r["values"], r["scored"])
    ref = {(i, k): run(S, t, *kind) for i, t in enumerate(tasks) for k, kind in enumerate(kinds)}
    # one thread, two contexts: one with the scorer, one without, used in turn
    ca, cb = R.new_context(), R.new_context()
    R.use_context(ca); R.set_mode("uni"); R.set_model(bst)
    R.use_context(cb)
    for i, t in enumerate(tasks):
        R.use_context(cb)
        assert run(R, t, False, False) == ref[(i, 0)]
        R.use_context(ca)
        assert run(R, t, True, False) == ref[(i, 1)] and run(R, t, True, True) == ref[(i, 2)]
    R.use_context(None); R.free_context(ca); R.free_context(cb)
    # two threads at once, each in its own context (made on first use)
    got, errs = {}, []

    def worker(w):
        try:
            R.set_mode("uni"); R.set_model(bst)
            for i, t in enumerate(tasks):
                for k, kind in enumerate(kinds):
                    if (i + k + w) % 2 == 0:
                        got[(i, k)] = run(R, t, *kind)
        except Exception as e:                       # pragma: no cover
            errs.append(e)
    th = [threading.Thread(target=worker, args=(w,)) for w in (0, 1)]
    for x in th:
        x.start()
    for x in th:
        x.join()
    assert not errs and got == ref, errs


if __name__ == "__main__":
    for nm, fn in list(globals().items()):
        if nm.startswith("test_"):
            try:
                fn()
            except pytest.skip.Exception as reason:
                print("skipped", nm, reason)
                continue
            print("ok", nm)
