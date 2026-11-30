"""Checks for featsynth.py: compiled loop-body transformers agree with the interpreter; the featurizer's
per-task caching does not change its output; selection never sees anything but the tasks it is given."""
import itertools, random, time
import numpy as np
import featsynth as FS
import reglang as R
from dsl import make_dataset, FUNCS, NPRIM

def main():                                                   # a script: nothing runs on import (30 November)
    rng = random.Random(1)
    # 1. compiled bodies == interpreter, on every grammatical body of <= 3 tokens, incl. overflow and big values
    n_bodies = n_calls = 0
    lists = [[rng.randint(-9, 9) for _ in range(rng.randint(0, 9))] for _ in range(25)]
    lists += [[rng.randint(-10**6, 10**6) for _ in range(rng.randint(1, 8))] for _ in range(10)]
    lists += [[rng.randint(1, 9) * 10**5 for _ in range(8)] for _ in range(5)] + [[0] * 8, [1] * 30, [2] * 25]
    for n in (1, 2, 3):
        for body in itertools.product(range(R.NT), repeat=n):
            if not R.grammatical(list(body)):
                continue
            f = FS.compile_body(body)
            n_bodies += 1
            for l in lists:
                r = R.run_body(body, l)
                assert f(l) == ([] if r is None else r[0]), (body, l)
                n_calls += 1
    print(f"compiled == interpreted on {n_bodies} bodies x {len(lists)} lists ({n_calls} calls)")
    ka, kb = FS.loop_kit(compiled=True), FS.loop_kit(compiled=False)
    assert ka.names == kb.names and all(f(l) == g(l) for f, g in zip(ka.fn, kb.fn) for l in lists)
    t0 = time.time(); [f(l) for _ in range(200) for f in ka.fn for l in lists[:25]]; ta = time.time() - t0
    t0 = time.time(); [f(l) for _ in range(200) for f in kb.fn for l in lists[:25]]; tb = time.time() - t0
    print(f"loop kit: {len(ka.fn)} transformers; compiled {1e6*ta/(200*25*len(ka.fn)):.2f} us/call vs interpreted {1e6*tb/(200*25*len(ka.fn)):.2f} us/call")

    # 2. featurizer: cached and uncached evaluation agree (list language), and a fresh featurizer agrees with a reused one
    tasks = make_dataset(60, "uniform", 4242)
    kit = FS.list_kit()
    for kind, profile in (("sym", "full"), ("full", "full"), ("sym", "minimal"), ("full", "minimal")):
        specs = FS.build_pool(kit, kind, profile)
        F = FS.Featurizer(specs, kit)
        for t in tasks:
            cur = t["ins"]
            for tok in t["prog"]:
                a = F([cur], t["outs"])                                   # cached target side
                b = FS.Featurizer(specs, kit)([cur], [list(o) for o in t["outs"]])   # fresh object, fresh copy of the target
                assert a == b and len(a) == len(specs) and all(0 <= v < c for v, c in zip(a, F.cards))
                cur = [FUNCS[tok](x) for x in cur]
        print(f"featurizer consistent: pool {kind}/{profile}, {len(specs)} candidates")
    k2 = FS.list_kit(2)
    print(f"depth-2 list kit: {len(k2.fn)} behaviourally distinct transforms")

    # 3. loop language: static caching of the input object does not change the output
    import klearn
    lt = R.make_dataset(40, 777)
    lk = FS.loop_kit()
    specs = FS.build_pool(lk, "sym", "full")
    Fs, Fn = FS.Featurizer(specs, lk, static=(4,)), FS.Featurizer(specs, lk)
    for t in lt:
        for j in range(len(t["prog"])):
            st = [R.run_body(t["prog"][:j], x) for x in t["ins"]]
            objs = [[s[i] for s in st] for i in range(4)] + [t["ins"]]
            assert Fs(objs, t["outs"]) == Fn(objs, [list(o) for o in t["outs"]])
    print(f"loop featurizer consistent with and without static caching: {len(specs)} candidates")

    # 4. a selected feature set is a subset of the pool and is reproducible
    from lab import Proto
    mk = lambda F: Proto("exec:fs", lambda cur, tgt: F([cur], tgt), F.cards)
    tr = make_dataset(400, "uniform", 4243)
    s1, l1 = FS.select(tr, kit, "sym", mk, NPRIM, 2, K=40)
    s2, l2 = FS.select(tr, kit, "sym", mk, NPRIM, 2, K=40)
    assert s1 == s2 and set(s1) <= set(FS.build_pool(kit, "sym")) and len(s1) <= 40
    print(f"selection reproducible: {len(s1)} features; first: {l1['top'][:3]}")
    print("all featsynth checks passed")


if __name__ == "__main__":
    main()
