"""Exploratory check for a "distance, not direction" search (27 November 2026; not a registered test).

Question: on the DeepCoder-style language, can a model tell from cheap relations between a search state and the
target that the state lies on a path to the target, and does that carry over from short programs to long ones?

  state   = the variables of a partial program (inputs and the lines so far), on all five examples
  on-path = a prefix of the reference program with r lines still to go (r = 1, 2, 3)
  random  = a random valid prefix of the same number of lines on the same inputs

A boosted-tree classifier (on-path against random) is trained on programs of at most 3 lines and tested on fresh
programs of 4 and 5 lines: the on-path state is ranked among 200 random states of the same depth. Features never
see the depth or the number of variables, and no feature executes a function of the language on the state except
the generic views named below (sorted, reversed, prefix, sums), which are flagged in the write-up.
"""
import random, sys, time
import numpy as np
import lightgbm as lgb
import deepcoder as D

LAMS = [g for _, g in D.LAM]


def rel_ll(v, y):
    """Relations between a list in the state and a list target (one example)."""
    lv, ly = len(v), len(y)
    sv, sy = set(v), set(y)
    same = lv == ly and lv > 0
    it = iter(v)
    subseq = all(any(a == b for b in it) for a in y)
    contig = ly <= lv and any(v[i:i + ly] == y for i in range(lv - ly + 1))
    d = [b - a for a, b in zip(v, y)] if same else []
    reach = {g(a) for a in v for g in LAMS} | sv
    return [float(lv == ly), float(ly < lv), ly / max(lv, 1) if lv else 0.0,
            float(sorted(v) == sorted(y)), float(y == v[::-1]), float(y == sorted(v)),
            float(v[:ly] == y), float(ly <= lv and v[lv - ly:] == y), float(contig), float(subseq),
            float(sy <= sv), len(sy & sv) / max(len(sy), 1),
            float(same and len(set(d)) == 1), float(same and any(all(b == c * a for a, b in zip(v, y)) for c in (-1, 2, 3, 4))),
            float(same and any(all(b == a // c for a, b in zip(v, y)) for c in (2, 3, 4))),
            sum(b in reach for b in y) / max(ly, 1),
            float(sum(v) == sum(y)), float(lv > 0 and ly > 0 and max(v) == max(y)), float(lv > 0 and ly > 0 and min(v) == min(y)),
            float(lv > 0 and ly > 0 and v[0] == y[0]), float(lv > 0 and ly > 0 and v[-1] == y[-1]), float(ly > 0 and lv > 0 and y[-1] == sum(v))]


def rel_li(v, y):
    """A list in the state and an integer target."""
    if not v:
        return [0.0] * 12
    return [float(y in v), float(y == len(v)), float(y == sum(v)), float(y == max(v)), float(y == min(v)), float(y == v[0]), float(y == v[-1]),
            float(y == sum(a > 0 for a in v)), float(y == sum(a < 0 for a in v)), float(y == sum(a % 2 == 0 for a in v)),
            float(y == sum(a % 2 == 1 for a in v)), float(any(y == g(a) for a in v for g in LAMS))]


def rel_il(n, y):
    return [float(len(y) == n), float(n < len(y)), float(n in y)]


def rel_ii(n, y):
    return [float(n == y), float(any(g(n) == y for g in LAMS)), float(abs(n - y) <= 1)]


NLL, NLI, NIL, NII = 22, 12, 3, 3


def features(envs, types, outs, out_type):
    """Best relation over the variables (max) and the relations of the newest variable; means over the examples."""
    nv = len(types)
    blocks = {"LL": [], "LI": [], "IL": [], "II": []}
    for j in range(nv):
        kind = types[j] + out_type
        fn = {"LL": rel_ll, "LI": rel_li, "IL": rel_il, "II": rel_ii}[kind]
        blocks[kind].append(np.mean([fn(envs[e][j], outs[e]) for e in range(len(outs))], 0))
    size = {"LL": NLL, "LI": NLI, "IL": NIL, "II": NII}
    best = np.concatenate([np.max(blocks[k], 0) if blocks[k] else np.full(size[k], -1.0) for k in ("LL", "LI", "IL", "II")])
    last_kind = types[-1] + out_type
    last = np.concatenate([blocks[k][-1] if k == last_kind else np.full(size[k], -1.0) for k in ("LL", "LI", "IL", "II")])
    if out_type == D.L_:
        tgt = [1.0, np.mean([len(o) for o in outs]), np.mean([o == sorted(o) for o in outs]), np.mean([all(a >= 0 for a in o) for o in outs]),
               np.mean([all(a % 2 == 0 for a in o) for o in outs])]
    else:
        tgt = [0.0, 0.0, 0.0, np.mean([o >= 0 for o in outs]), np.mean([o % 2 == 0 for o in outs])]
    return np.concatenate([best, last, tgt])


def run_prefix(task, k):
    envs = [D.run(task["prog"][:k], task["sig"], ins) for ins in task["ins"]]
    types = list(task["sig"]) + [D.FUNCS[f][2] for f, _ in task["prog"][:k]]
    return envs, types


def random_prefix(rng, task, k):
    """A random valid prefix of k lines on the task's inputs (None if none was found)."""
    types, envs = list(task["sig"]), [list(x) for x in task["ins"]]
    for _ in range(k):
        for _try in range(30):
            f = rng.randrange(D.NF)
            ch = D.arg_choices(types, f)
            if not ch:
                continue
            args = rng.choice(ch)
            vals = [D.apply(f, [e[a] for a in args]) for e in envs]
            if all(v is not None for v in vals) and all(repr(vals) != repr([e[j] for e in envs]) for j in range(len(types))):
                break
        else:
            return None
        for e, v in zip(envs, vals):
            e.append(v)
        types.append(D.FUNCS[f][2])
    return envs, types


def rows(tasks, rng, n_neg):
    X, y, r = [], [], []
    for t in tasks:
        L = len(t["prog"])
        for k in range(0, L):                                   # k lines done, L - k to go
            if L - k > 3:
                continue
            envs, types = run_prefix(t, k)
            X.append(features(envs, types, t["outs"], t["out_type"])); y.append(1); r.append(L - k)
            for _ in range(n_neg if k > 0 else 0):              # with no line done there is only one state
                s = random_prefix(rng, t, k)
                if s:
                    X.append(features(s[0], s[1], t["outs"], t["out_type"])); y.append(0); r.append(L - k)
    return np.array(X), np.array(y), np.array(r)


def rank_test(model, tasks, rng, n_neg=200):
    out = {}
    for t in tasks:
        L = len(t["prog"])
        for rr in (1, 2, 3):
            k = L - rr
            if k < 1:
                continue
            envs, types = run_prefix(t, k)
            true = repr([e[len(t["sig"]):] for e in envs])
            F = [features(envs, types, t["outs"], t["out_type"])]
            for _ in range(n_neg):
                s = random_prefix(rng, t, k)
                if s and repr([e[len(t["sig"]):] for e in s[0]]) != true:
                    F.append(features(s[0], s[1], t["outs"], t["out_type"]))
            p = model.predict_proba(np.array(F))[:, 1]
            rank = 1 + int((p[1:] > p[0]).sum()) + 0.5 * int((p[1:] == p[0]).sum())
            out.setdefault((L, rr), []).append((rank, len(F)))
    return out


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "oracle":
    # how far does a PERFECT guide of the present kind get? (it knows exactly which functions the program uses)
    for L in (3, 4, 5):
        d = D.make_dataset(60, 100 + L, (L,))
        ok = [r[0] for r in (D.search(t, D.presence(t) + 0.0, 10000) for t in d) if r[0]]
        print(f"{L} lines, the true set of functions as the guide: solved {100*len(ok)/len(d):.0f}% of {len(d)} within 10,000 candidates (median {int(np.median(ok))})", flush=True)
    raise SystemExit

if __name__ == "__main__":
    t0 = time.time()
    n_train = int(sys.argv[1]) if len(sys.argv) > 1 else 6000
    rng = random.Random(20)
    short = D.make_dataset(n_train, 2001, (1, 2, 3))
    alln = D.make_dataset(n_train, 2002, (1, 2, 3, 4, 5))
    test = D.make_dataset(300, 2003, (4, 5))
    print(f"tasks made in {time.time()-t0:.0f}s", flush=True)
    res = {}
    for name, tr in (("trained on programs of 1-3 lines", short), ("trained on programs of 1-5 lines", alln)):
        X, y, r = rows(tr, rng, 3)
        m = lgb.LGBMClassifier(n_estimators=300, num_leaves=31, learning_rate=0.05, subsample=0.8, subsample_freq=1, colsample_bytree=0.8, verbose=-1)
        m.fit(X, y)
        out = rank_test(m, test, random.Random(21))
        print(f"{name}: {len(y):,} states ({time.time()-t0:.0f}s)")
        for (L, rr), v in sorted(out.items()):
            ranks = np.array([a for a, _ in v]); n = np.mean([b for _, b in v])
            print(f"   {L}-line programs, {rr} line(s) to go: on-path state ranked first in {100*np.mean(ranks <= 1):.0f}%, in the top 5 in {100*np.mean(ranks <= 5):.0f}%, "
                  f"in the top 20 in {100*np.mean(ranks <= 20):.0f}% (among {n:.0f} states; median rank {np.median(ranks):.0f}; {len(v)} tasks)", flush=True)
        res[name] = {f"{L},{rr}": [float(np.mean(np.array([a for a, _ in v]) <= c)) for c in (1, 5, 20)] for (L, rr), v in out.items()}
    import json, os
    json.dump(res, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results", "explore20_distance.json"), "w"), indent=1)
