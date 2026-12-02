"""Checks for the superoptimizer: the three meanings of every operation agree (C, Python, Z3), every task's two
specifications agree, and the loop proves a few short tasks and rejects a wrong program with a counterexample."""
import random

import voc_b64 as V
import superopt


def _values(n, seed):
    rng = random.Random(seed)
    edge = [0, 1, -1, 2, -2, 63, 64, 127, (1 << 63) - 1, -(1 << 63), 0x5555555555555555, V.s64(0xAAAAAAAAAAAAAAAA)]
    return edge + [V._number(rng) for _ in range(n)]


def test_c_python_z3():
    import xe
    import z3
    E = xe.Engine(V)
    ops = V.z3_ops()
    vals = _values(300, 1)
    rng = random.Random(2)
    for f, (name, types, _, _) in enumerate(V.FUNCS):
        for _ in range(400):
            args = [rng.choice(vals) for _ in types]
            py = V.apply(f, args)
            assert E.apply(f, args) == py, (name, args)
            zv = z3.simplify(ops[name](*[z3.BitVecVal(a, 64) for a in args])).as_long()
            assert V.s64(zv) == py, (name, args, zv, py)


def test_specs_agree():
    import z3
    vals = _values(200, 3)
    rng = random.Random(4)
    for t in superopt._tasks():
        for _ in range(60 if t["id"].startswith("H") else 300):
            args = [rng.choice(vals) for _ in range(t["nin"])]
            zv = z3.simplify(t["z3"](*[z3.BitVecVal(a, 64) for a in args])).as_long()
            assert V.s64(zv) == t["py"](*args), (t["id"], args)


def test_loop():
    S = superopt.Superopt()
    T = {t["id"]: t for t in superopt._tasks()}
    for k, lines in (("P1", 2), ("P3", 2), ("P9", 3)):
        r = S.solve(T[k], time_limit=30.0)
        assert r["status"] == "proved" and r["lines"] <= lines, (k, r)
    import z3
    xs = [z3.BitVec("x0", 64)]
    wrong = [(3, (0,)), (23, (0, 1))]                   # x ^ (x - 1) is not x & (x - 1)
    s = z3.Solver()
    s.add(superopt.to_z3(wrong, xs) != T["P1"]["z3"](*xs))
    assert s.check() == z3.sat


def test_repeats():
    """the same task gives the same rounds after other tasks in the same process (a Z3 context per task)"""
    T = {t["id"]: t for t in superopt._tasks()}
    S = superopt.Superopt()
    a = S.solve(T["P10"], time_limit=30.0)
    for k in ("P9", "Q2"):
        S.solve(T[k], time_limit=5.0)
    b = S.solve(T["P10"], time_limit=30.0)
    assert [x["program"] for x in a["log"]] == [x["program"] for x in b["log"]]


def test_partner_then_shrink():
    T = {t["id"]: t for t in superopt._tasks()}
    S = superopt.Superopt(partner=True)
    r = S.solve(T["P1"], time_limit=30.0)
    assert r["status"] == "proved" and r["lines"] == 2 and r["shortest"] == "fewer exhausted", r
