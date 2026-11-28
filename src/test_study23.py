"""Checks of the parts added for study 23. Run: python3 test_study23.py
1. Every pair relation computed in relkern.c equals a plain Python version (all 725 templates of the pool).
2. The features of a state computed step by step in the search equal those computed from all its variables at once
   (both engines; hand-written and generated relations of single variables underneath).
3. The pairs of functions that undo each other (engine3.partner_rules) hold on lists they were not found on, and a
   search that uses them returns only programs that solve their task.
4. Dropping the lines a solution does not need leaves its answers unchanged.
5. Recording a trace does not change the candidates of a search.
"""
import random

import numpy as np

import deepcoder as DC
import distsearch as DS
import engine3 as E3
import genrel as G


def _guides(tasks, rng, noise=0.3):
    return [np.tile(DC.presence(t) + noise * rng.random(DC.NF), (DC.MAXT, 1)) + 0.05 * rng.random((DC.MAXT, DC.NF)) for t in tasks]


def _red(v):
    v = v if isinstance(v, list) else [v]
    return [len(v), sum(v), min(v), max(v), v[0], v[-1]] if v else [0] * 6


OPS = [lambda a, b: a + b, lambda a, b: a - b, lambda a, b: a * b, min, max]


def _pair_python(t, a, b, tgt):
    """One template for the ordered pair (a, b): lists of 5 values each."""
    o, r1, r2, r3 = t
    A, B, T = [_red(x) for x in a], [_red(x) for x in b], [_red(x) for x in tgt]
    if r1 >= 0:
        return sum(OPS[o](A[e][r1], B[e][r2]) == T[e][r3] for e in range(len(tgt))) / len(tgt)
    return sum(all(OPS[o](A[e][r], B[e][r]) == T[e][r] for e in range(len(tgt))) for r in range(6)) / 6.0


def test_pair_relations_equal_python():
    pool = G.pair_pool()
    hand = set(G.PAIR_TEMPLATES)
    mirror = lambda t: (t[0], t[2], t[1], t[3])
    assert len(pool) == len(set(pool)) == 725 and all(t in set(pool) or mirror(t) in set(pool) for t in hand)
    rel = G.PairRel(DS.Target, pool)
    rng, worst, n = random.Random(0), 0.0, 0
    for t in DC.make_dataset(25, 831, (2, 3, 4, 5)):
        T = rel(t["outs"], t["out_type"])
        env = [list(x) for x in t["ins"]]
        vals = [[x[j] for x in t["ins"]] for j in range(len(t["sig"]))]
        for f, args in t["prog"][:-1]:
            v = [DC.apply(f, [env[e][a] for a in args]) for e in range(5)]
            vals.append(v)
            for e in range(5):
                env[e].append(v[e])
        vals.append([[rng.randint(-9, 9) for _ in range(rng.randint(0, 6))] for _ in range(5)])
        types = ["L" if isinstance(v[0], list) else "I" for v in vals]
        x = T.state(list(zip(vals, types)), (vals[-1], types[-1]))
        nr, P = T.nrel, len(pool)
        best, last = x[2 * nr:2 * nr + P], x[2 * nr + P:2 * nr + 2 * P]
        for j, tp in enumerate(pool):
            ref_last = max(max(_pair_python(tp, a, vals[-1], t["outs"]), _pair_python(tp, vals[-1], a, t["outs"])) for a in vals[:-1])
            ref_best = max(max(_pair_python(tp, vals[i], vals[k], t["outs"]), _pair_python(tp, vals[k], vals[i], t["outs"]))
                           for i in range(len(vals)) for k in range(i))
            worst = max(worst, abs(last[j] - ref_last), abs(best[j] - ref_best))
            n += 1
    assert n > 10000 and worst < 1e-12, worst


def test_pairs_step_by_step_equal_all_at_once():
    rng = np.random.default_rng(0)
    tasks = DC.make_dataset(40, 820, (2, 3, 4, 5))
    PL = _guides(tasks, rng)
    kit = G.make_kit(G.CLAMP)
    specs = [s for s in G.graded_pool(kit, side="target") if s[0] != "FIXT"]
    for base in (DS.Target, G.FastTypedRel(specs[:60], specs[100:120], kit)):
        for templates in (None, G.pair_pool()[::9]):
            pr = G.PairRel(base, templates)
            for eng, kw in ((None, dict(dedup="set", last_type=True)), (E3.search, dict(live=True, commute=True))):
                R = DS.collect(tasks, PL, 300, np.random.default_rng(1), n_neg=20, raw=True, rel=pr, engine=eng, **kw)
                X2 = DS.features_of(tasks, R, pr)
                assert len(R["y"]) > 300 and np.abs(X2 - R["X"]).max() < 1e-6


def test_partner_rules_hold_and_solutions_too():
    rules = E3.partner_rules()
    assert rules, "no pair of functions that undo each other was found"
    rng = random.Random(5)
    for f, g, y_first, known, order in rules:
        for _ in range(200):
            n = rng.randint(1, 9)
            a, b = [rng.randint(-15, 15) for _ in range(n)], [rng.randint(-15, 15) for _ in range(n)]
            y = DC.apply(f, [a, b])
            k, missing = (a, b) if known == 0 else (b, a)
            assert DC.apply(g, [y, k] if y_first else [k, y]) == missing
            assert DC.apply(f, [k, missing] if order == 0 else [missing, k]) == y
    nrng = np.random.default_rng(2)
    tasks = DC.make_dataset(60, 832, (3, 4, 5))
    solved = [0, 0]
    for t, pl in zip(tasks, _guides(tasks, nrng)):
        for j, p in enumerate((None, rules)):
            r = E3.search(t, pl, 3000, partner=p)
            if r["prog"] is not None:
                assert DC.check(t, list(r["prog"]))
                solved[j] += 1
            assert (r["hidden"] > 0) == (p is not None and t["out_type"] == DC.L_) or r["n"] < 5
    print(f"   {len(rules)} rules; 60 tasks at 3,000 candidates: solved without the look-up {solved[0]}, with it {solved[1]}")


def test_dropping_dead_lines_keeps_the_answer():
    rng = random.Random(3)
    n = 0
    for t in DC.make_dataset(200, 833, (2, 3, 4)):
        # put a line nobody reads in front of a random line of the reference program
        prog, n_in = list(t["prog"]), len(t["sig"])
        pos = rng.randrange(len(prog))
        types = list(t["sig"]) + [DC.FUNCS[f][2] for f, _ in prog[:pos]]
        cands = [(f, a) for f in range(DC.NF) for a in DC.arg_choices(types, f)]
        f, a = rng.choice(cands)
        shifted = [(g, tuple(x + 1 if x >= n_in + pos else x for x in args)) for g, args in prog[pos:]]
        longer = prog[:pos] + [(f, tuple(a))] + shifted
        if DC.run(longer, t["sig"], t["ins"][0]) is None or len(longer) > DC.MAXT:
            continue
        s = E3.strip_dead(t, longer)
        assert E3.dead_lines(t, s) == 0 and len(s) <= len(prog)
        for ins in t["ins"]:
            assert DC.run(list(s), t["sig"], ins)[-1] == DC.run(prog, t["sig"], ins)[-1]
        n += 1
    assert n > 100


def test_trace_does_not_change_the_search():
    rng = np.random.default_rng(4)
    tasks = DC.make_dataset(30, 834, (3, 4, 5))
    for t, pl in zip(tasks, _guides(tasks, rng)):
        a = E3.search(t, pl, 2000)
        tr = []
        b = E3.search(t, pl, 2000, rel=G.PairRel(DS.Target), trace=tr)
        assert a["cands"] == b["cands"] and a["prog"] == b["prog"] and a["n"] == b["n"]
        assert tr or a["n"] < 5                                # a task solved by its very first line leaves no state to record


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print(name, "ok")
