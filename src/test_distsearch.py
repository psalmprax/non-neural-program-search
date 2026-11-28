"""Checks of the study-20 search (distsearch.py). Run: python3 test_distsearch.py  (or pytest test_distsearch.py)

1. With default settings and no state model, the search executes the same candidates and returns the same
   programs as study 16's search (nnps.domains.search_lines).
2. The state features assembled in C equal the features built from scratch in Python.
3. The tree evaluator in C equals LightGBM's raw score.
4. Every program the search returns, with any engine setting and with a state model, solves its task.
5. Features recomputed from the raw states of a trace equal the features computed during the search.
6. The engine with states as sets never executes more candidates than the old one before its solution.
"""
import numpy as np

import deepcoder as DC
import distsearch as DS


def _guides(tasks, rng, noise=0.3):
    return [np.tile(DC.presence(t) + noise * rng.random(DC.NF), (DC.MAXT, 1)) + 0.05 * rng.random((DC.MAXT, DC.NF)) for t in tasks]


def test_same_candidates_as_study16():
    from nnps.domains import search_lines
    rng = np.random.default_rng(0)
    tasks = DC.make_dataset(30, 777, (3, 4))
    PL = _guides(tasks, rng, 0.1)
    for t, pl in zip(tasks, PL):
        a = search_lines(t, pl, 2000)
        b = DS.search(t, pl, 2000)
        assert a[0] == b["cands"] and a[1] == b["prog"]


def test_features_from_c_equal_python():
    n = 0
    for t in DC.make_dataset(60, 780, (3, 4, 5)):
        T = DS.Target(t["outs"], t["out_type"])
        states, _, _ = DS.program_states(t, t["prog"])
        envs, types = [list(x) for x in t["ins"]], list(t["sig"])
        for i, (f, args) in enumerate(t["prog"][:-1]):
            vals = [DC.apply(f, [envs[e][a] for a in args]) for e in range(len(envs))]
            for e in range(len(envs)):
                envs[e].append(vals[e])
            types.append(DC.FUNCS[f][2])
            best = np.full(DS.NREL, -1.0)
            for j, ty in enumerate(types):
                best = np.maximum(best, np.array(T.relations([envs[e][j] for e in range(len(envs))], ty)))
            last = np.array(T.relations(vals, DC.FUNCS[f][2]))
            assert np.allclose(np.concatenate([best, last, T.facts]), states[i][0])
            n += 1
    assert n > 100


def _small_model(rng):
    tasks = DC.make_dataset(200, 778, (2, 3, 4))
    R = DS.collect(tasks, _guides(tasks, rng), 300, rng)
    flat, info, booster = DS.fit_state_model(R["X"].astype(np.float64), R["y"].astype(int), R["task"])
    return R, flat, info, booster


def test_trees_in_c_equal_lightgbm_and_solutions_hold():
    rng = np.random.default_rng(1)
    R, flat, info, booster = _small_model(rng)
    assert info["trees"] > 0 and set(np.unique(R["y"])) == {0, 1}
    m = DS.StateModel(flat, w=4.0)
    raw = booster.predict(R["X"][:300].astype(np.float64), raw_score=True)
    mine = np.array([m.logit(x) for x in R["X"][:300]])
    assert np.abs(raw - mine).max() < 1e-9
    tasks = DC.make_dataset(20, 779, (4, 5))
    solved = 0
    for t, pl in zip(tasks, _guides(tasks, rng)):
        for kw in (dict(), dict(dedup="set", last_type=True), dict(model=m), dict(model=m, dedup="set", last_type=True), dict(model=m, accumulate=True)):
            r = DS.search(t, pl, 3000, **kw)
            if r["prog"] is not None:
                assert DC.check(t, list(r["prog"])) and r["cands"] <= 3000
                solved += 1
    assert solved > 0


def test_raw_traces_give_the_same_features():
    """Features recomputed from the raw states of a trace equal the features computed during the search."""
    rng = np.random.default_rng(3)
    tasks = DC.make_dataset(40, 782, (2, 3, 4, 5))
    R = DS.collect(tasks, _guides(tasks, rng), 500, rng, raw=True, dedup="set", last_type=True)
    assert len(R["states"]) == len(R["y"]) and len(R["values"]) == len(tasks)
    X2 = DS.features_of(tasks, R, DS.Target)
    assert X2.shape == R["X"].shape and np.abs(X2 - R["X"]).max() < 1e-6


def test_set_states_never_later():
    rng = np.random.default_rng(2)
    tasks = DC.make_dataset(30, 781, (3, 4))
    for t, pl in zip(tasks, _guides(tasks, rng)):
        a, b = DS.search(t, pl, 3000), DS.search(t, pl, 3000, dedup="set")
        if a["cands"] is not None:
            assert b["cands"] is not None and b["cands"] <= a["cands"]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print(name, "ok")


def test_compiled_relations_equal_python():
    """Study 22: relkern.c gives the numbers of genrel.GradedFeaturizer for every relation of the target-only pool."""
    import random
    import genrel as G
    kit = G.make_kit(G.CLAMP)
    specs = G.graded_pool(kit, side="target")
    fast, slow = G.FastGradedRel(specs, kit), G.GradedRel(specs, kit)
    rng, worst, n = random.Random(0), 0.0, 0
    for t in DC.make_dataset(40, 811, (1, 2, 3, 4, 5)):
        Tf, Ts = fast(t["outs"], t["out_type"]), slow(t["outs"], t["out_type"])
        vals = [([x[j] for x in t["ins"]], t["sig"][j]) for j in range(len(t["sig"]))]
        env = [list(x) for x in t["ins"]]
        for f, args in t["prog"]:
            v = [DC.apply(f, [env[e][a] for a in args]) for e in range(5)]
            vals.append((v, DC.FUNCS[f][2]))
            for e in range(5):
                env[e].append(v[e])
        for _ in range(4):
            vals.append(([[rng.randint(-30, 30) for _ in range(rng.randint(0, 10))] for _ in range(5)], "L") if rng.random() < 0.7
                        else ([rng.randint(-10, 20) for _ in range(5)], "I"))
        for v, ty in vals:
            worst = max(worst, max(abs(p - q) for p, q in zip(list(Tf.relations(v, ty)), Ts.vector(v, ty))))
            n += 1
    assert n > 200 and worst < 1e-12, worst


if __name__ == "__main__":
    test_compiled_relations_equal_python()
    print("test_compiled_relations_equal_python ok")
