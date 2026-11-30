"""Checks for the third-study code."""
import random
import numpy as np
import reglang as R, bidir, lookahead, klearn
from dsl import FUNCS, NPRIM, make_dataset, run

def main():                                                   # a script: nothing runs on import (30 November)
    rng = random.Random(0)

    # 1. loop language: generator yields grammatical, minimal, reproducible tasks; reference prefixes survive the pruning rule
    tasks = R.make_dataset(400, 123)
    assert [t["prog"] for t in tasks[:50]] == [t["prog"] for t in R.make_dataset(50, 123)]
    for t in tasks:
        body = t["prog"]
        assert R.grammatical(body) and [R.run_body(body, x)[0] for x in t["ins"]] == t["outs"]
        for j in range(1, len(body) + 1):                       # pruning rule must never cut a reference path
            st = [R.run_body(body[:j], x) for x in t["ins"]]
            assert all(s is not None and s[0][:s[4]] == o[:s[4]] for s, o in zip(st, t["outs"])), (body, j)
        for j in range(len(body)):                              # every reference step is an allowed move
            assert body[j] in R.allowed(tuple(body[:j]))
    print("loop language: 400 tasks grammatical and reproducible; pruning rule never cuts a reference path")
    c = [R.rl_search(klearn.BlindK(R.NT), R.RProto("prefix"), t, 800)[0] for t in tasks[:60] if len(t["prog"]) <= 2]
    assert all(x is not None for x in c)
    print(f"loop language: blind search finds all {len(c)} one- and two-token programs")

    # 2. backward moves really invert their primitive
    for tok, inv in bidir.INV.items():
        for _ in range(300):
            x = [rng.randint(-9, 9) for _ in range(rng.randint(1, 9))]
            y = FUNCS[tok](x)
            assert inv(y) == x, (tok, x)
            z = [rng.randint(-9, 9) for _ in range(rng.randint(1, 9))]
            back = inv(z)
            assert back is None or FUNCS[tok](back) == z
    print(f"backward search: {len(bidir.INV)} inverses verified in both directions")
    X, y = bidir.dataset(make_dataset(200, "uniform", 5), True)
    assert y.max() < NPRIM + bidir.NB and (y >= NPRIM).sum() > 0 and X.shape[1] == len(bidir.CARDS)
    assert all((X[:, j] < c).all() for j, c in enumerate(bidir.CARDS))

    # 3. look-ahead: successors are distinct, valid, and include the reference step
    for t in make_dataset(200, "uniform", 6):
        cur = t["ins"]
        for tok in t["prog"]:
            if cur == t["outs"]:
                break
            ref = [FUNCS[tok](x) for x in cur]
            succ = lookahead.successors(cur, t["outs"])
            keys = [tuple(map(tuple, n)) for _, n in succ]
            assert len(set(keys)) == len(keys)
            assert ref == cur or any(n == ref for _, n in succ)
            cur = ref
    print("look-ahead: successor sets are duplicate-free and always contain the reference step")

    # 4. raw architectures: the order of the examples must not change the prediction
    from rawnet import RawNet, PADV, pad
    for arch in ("deepsets", "transformer"):
        net = RawNet(arch, 24, 18, [25, 5], d=32, max_epochs=1, seed=0)
        Xr = np.array([sum((pad([rng.randint(-9, 9) for _ in range(rng.randint(3, 9))], 9) * 2 for _ in range(5)), []) + [rng.randrange(25), rng.randrange(5)] for _ in range(300)])
        yr = np.array([rng.randrange(24) for _ in range(300)])
        net.batch = 100
        net.fit(Xr, yr, Xr[:100], yr[:100])
        row = Xr[0].copy()
        perm = row.copy()
        perm[:90] = row[:90].reshape(5, 18)[[3, 0, 4, 1, 2]].ravel()
        assert np.allclose(net.p(row), net.p(perm), atol=1e-5), arch
        assert abs(net.p(row).sum() - 1) < 1e-9
    print("raw architectures: predictions are invariant to the order of the examples")
    print("ALL CHECKS PASSED")


if __name__ == "__main__":
    main()
