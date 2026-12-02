"""Kill-test 1 (exploratory, after study 29; proposed in an outside review): do information-type features of a
value, that do not depend on the vocabulary, help the value scorer? Each value of a trace is compared with the
target across the examples:

  part_viol    share of example pairs where the value is equal and the target differs (no function of the value
               alone can then give the target), over all pairs and over the pairs where the value is equal
  part_inv     share of pairs where the value differs and the target is equal
  distinct     distinct values / examples, distinct targets / examples
  bits         number value and number target: share of the target's 32 bits that are a function of the same bit
               of the value across the examples, of any single bit of the value, and constant
  elements     sequence value and sequence target: a consistent element map position by position (all, share),
               share of the target's elements present in the value, longest common run / target length, and whether
               the target's length is a function of the value's length
  mixed        whether the target's length is a function of a number value, or the value's length of a number target

Data: training programs of the development seed (100), every third, traced by the plain search with the 69
universal features and the values themselves. Held-out tenth by task. Kill criterion, fixed before the run (from
the review): the features are dropped unless they raise the bit-vector held-out AUC by more than 0.05, or raise the
leave-one-vocabulary-out AUC in all three vocabularies. python3 killtest1.py -> results/killtest1.json"""
import json
import os

import numpy as np

import run29
import xe

M32 = 0xFFFFFFFF


def info(typ, v, ttyp, y):
    n = len(y)
    pairs = [(a, b) for a in range(n) for b in range(a + 1, n)]
    eqv = [v[a] == v[b] for a, b in pairs]
    eqy = [y[a] == y[b] for a, b in pairs]
    viol = sum(1 for p, q in zip(eqv, eqy) if p and not q)
    inv = sum(1 for p, q in zip(eqv, eqy) if q and not p)
    f = [viol / len(pairs), viol / max(1, sum(eqv)), inv / len(pairs), len(set(v)) / n, len(set(y)) / n]
    bits = [-1.0] * 3
    if typ == "I" and ttyp == "I":
        same = anyb = const = 0
        vb = [[(x & M32) >> j & 1 for j in range(32)] for x in v]
        yb = [[(x & M32) >> j & 1 for j in range(32)] for x in y]
        for j in range(32):
            col = [r[j] for r in yb]
            if len(set(col)) == 1:
                const += 1
                continue
            def fn_of(k):
                m = {}
                for e in range(n):
                    if m.setdefault(vb[e][k], col[e]) != col[e]:
                        return False
                return True
            same += fn_of(j)
            anyb += any(fn_of(k) for k in range(32))
        bits = [same / 32, anyb / 32, const / 32]
    elems = [-1.0] * 5
    if typ == "L" and ttyp == "L":
        cons, ok_all, pos, tot = {}, 1, 0, 0
        for e in range(n):
            if len(v[e]) != len(y[e]):
                ok_all = 0
            for a, b in zip(v[e], y[e]):
                tot += 1
                if cons.setdefault(a, b) == b:
                    pos += 1
                else:
                    ok_all = 0
        inv_share = np.mean([sum(1 for c in y[e] if c in set(v[e])) / len(y[e]) if y[e] else 1.0 for e in range(n)])

        def lcs(s, t):
            best, prev = 0, [0] * (len(t) + 1)
            for a in s:
                cur = [0] * (len(t) + 1)
                for j, b in enumerate(t):
                    if a == b:
                        cur[j + 1] = prev[j] + 1
                        best = max(best, cur[j + 1])
                prev = cur
            return best
        lcsr = np.mean([lcs(v[e], y[e]) / len(y[e]) if y[e] else 1.0 for e in range(n)])
        m, lf = {}, 1
        for e in range(n):
            if m.setdefault(len(v[e]), len(y[e])) != len(y[e]):
                lf = 0
        elems = [ok_all, pos / max(1, tot), inv_share, lcsr, lf]
    mixed = [-1.0, -1.0]
    if typ == "I" and ttyp == "L":
        m, ok = {}, 1
        for e in range(n):
            if m.setdefault(v[e], len(y[e])) != len(y[e]):
                ok = 0
        mixed[0] = ok
    if typ == "L" and ttyp == "I":
        m, ok = {}, 1
        for e in range(n):
            if m.setdefault(y[e], len(v[e])) != len(v[e]):
                ok = 0
        mixed[1] = ok
    return f + bits + elems + mixed


def data(voc, every=3):
    V = run29.V_(voc)
    E = xe.Engine(V)
    E.set_mode("uni")
    X, I, Y, G = [], [], [], []
    for j, t in enumerate(run29.train_tasks(voc, 100)):
        if j % every:
            continue
        x, y, _, vals = E.trace(t, maxl=len(t["prog"]), with_values=True)
        tt = t["out_type"]
        yv = [tuple(o) if tt == "L" else o for o in t["outs"]]
        if tt == "L" and V.NAME == "st":
            yv = [tuple(ord(c) for c in o) if isinstance(o, str) else tuple(o) for o in t["outs"]]
        for k in range(len(y)):
            typ, v = vals[k]
            I.append(info(typ, v, tt, yv))
        X.append(x); Y.append(y); G.append(np.full(len(y), j))
    return np.concatenate(X), np.array(I, np.float32), np.concatenate(Y), np.concatenate(G)


def fit(X, y, seed=1):
    import lightgbm as lgb
    return lgb.train(dict(objective="binary", learning_rate=0.1, num_leaves=16, max_depth=4, min_data_in_leaf=50, feature_fraction=0.8,
                          bagging_fraction=0.8, bagging_freq=1, verbose=-1, num_threads=1, seed=seed), lgb.Dataset(X, y), num_boost_round=64)


def auc(y, p):
    from sklearn.metrics import roc_auc_score
    return round(float(roc_auc_score(y, p)), 4)


def main():
    D = {v: data(v) for v in run29.VOCS}
    out = {"rows": {v: int(len(D[v][2])) for v in D}, "own": {}, "leave one out": {}}
    for v in run29.VOCS:
        X, I, y, g = D[v]
        va = g % 10 == 0
        both = np.hstack([X, I])
        out["own"][v] = {"universal": auc(y[va], fit(X[~va], y[~va]).predict(X[va])),
                         "universal + information": auc(y[va], fit(both[~va], y[~va]).predict(both[va]))}
    for v in run29.VOCS:
        others = [w for w in run29.VOCS if w != v]
        Xo = np.concatenate([D[w][0] for w in others]); Io = np.concatenate([D[w][1] for w in others]); yo = np.concatenate([D[w][2] for w in others])
        X, I, y, g = D[v]
        out["leave one out"][v] = {"universal": auc(y, fit(Xo, yo).predict(X)),
                                   "universal + information": auc(y, fit(np.hstack([Xo, Io]), yo).predict(np.hstack([X, I])))}
    bv_gain = out["own"]["bv"]["universal + information"] - out["own"]["bv"]["universal"]
    loo_up = all(out["leave one out"][v]["universal + information"] > out["leave one out"][v]["universal"] for v in run29.VOCS)
    out["bit-vector own AUC gain"] = round(bv_gain, 4)
    out["leave-one-out AUC up in all three"] = loo_up
    out["verdict"] = "kept" if (bv_gain > 0.05 or loo_up) else "dropped"
    json.dump(out, open(os.path.join(run29.RES, "killtest1.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
