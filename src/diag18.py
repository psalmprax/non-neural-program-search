"""Diagnostics before study 18: where the system falls behind, from results already on disk."""
import os, json
os.environ.setdefault("TN_MAXLEN", "7")
import numpy as np
import banksim as B

# 1. sequence models on BankSim payment tokens: bits per token, and whether more history helps
d = B.load()
z = np.load(os.path.join(os.path.dirname(B.CSV), "cache17", "surprise.npz"))
npv = d.n_prev.values
bands = [(0, 1), (1, 4), (4, 16), (16, 64), (64, 999)]
print("1. bits per payment token by how many earlier payments the customer has (models never saw these customers)")
print(f"{'model':16s} {'all':>6s} " + " ".join(f"{a}-{b-1 if b<999 else '+':>3}".rjust(8) for a, b in bands))
out1 = {}
for k in z.files:
    s = z[k] / np.log(2)
    row = [float(s.mean())] + [float(s[(npv >= a) & (npv < b)].mean()) for a, b in bands]
    out1[k] = row
    print(f"{k.replace('_AND_', '&'):16s} " + " ".join(f"{x:8.3f}" for x in row))

# 2. program search: solved share by program length (DeepCoder-style language, seeds 3-5, 10,000 candidates)
print("\n2. solved within 10,000 candidates by program length (DeepCoder-style language, seeds 3-5)")
R = {}
for s in (3, 4, 5):
    r = json.load(open(f"../results/results16_scale_{s}.json"))
    L = np.array(r["ref_len"])
    for arm, v in r["results"].items():
        c = np.array([x if x is not None else 10 ** 9 for x in v["cands"]])
        for l in (3, 4, 5):
            R.setdefault(arm, {}).setdefault(l, []).extend((c[L == l] <= 10000).tolist())
out2 = {}
for arm in ("trees", "lines", "nn", "trees&nn", "lines&nn"):
    out2[arm] = {l: float(np.mean(R[arm][l])) for l in (3, 4, 5)}
    print(f"{arm:10s} " + "  ".join(f"{l} lines {100*out2[arm][l]:5.1f}% (n={len(R[arm][l])})" for l in (3, 4, 5)))
    p = [out2[arm][l] ** (1 / l) for l in (3, 4, 5)]
    print(f"{'':10s} implied per-line success if lines were independent: " + ", ".join(f"{x:.3f}" for x in p))

# 3. fraud rules: how F1 grows with the size of the model (same features, thresholds chosen on validation)
print("\n3. BankSim: test F1 by model size")
import pandas as pd
from sklearn.tree import DecisionTreeClassifier
from sklearn.metrics import precision_recall_curve
import lightgbm as lgb
y = d.fraud.values.astype(bool); per = d.period.values
TR, VA, TE = per == 0, per == 1, per == 2
X = pd.DataFrame({c: d[c].astype("category").cat.codes for c in ("category", "merchant", "age", "gender")})
for c in ("amount", "ratio", "n_prev", "new_cat", "new_merch", "gap"):
    X[c] = d[c].values
Xo = pd.get_dummies(X, columns=["category", "merchant", "age", "gender"]).astype(float)


def f1_at_val_threshold(score):
    p, r, t = precision_recall_curve(y[VA], score[VA])
    f = 2 * p * r / np.maximum(p + r, 1e-12)
    thr = t[int(np.nanargmax(f[:-1]))]
    pred = score >= thr
    tp, fp, fn = (pred & y & TE).sum(), (pred & ~y & TE).sum(), (~pred & y & TE).sum()
    return 2 * tp / max(2 * tp + fp + fn, 1)


out3 = {}
for depth in (1, 2, 3, 4, 5, 6, 8, 12):
    t = DecisionTreeClassifier(max_depth=depth, min_samples_leaf=20, random_state=0).fit(Xo[TR], y[TR])
    out3[f"one tree, depth {depth}"] = (int(t.get_n_leaves()), float(f1_at_val_threshold(t.predict_proba(Xo)[:, 1])))
cat = ["category", "merchant", "age", "gender"]
dtr = lgb.Dataset(X[TR], y[TR], categorical_feature=cat, free_raw_data=False)
for rounds, leaves in ((1, 8), (5, 8), (20, 8), (100, 8), (300, 31)):
    b = lgb.train(dict(objective="binary", learning_rate=0.1, num_leaves=leaves, min_data_in_leaf=50, verbose=-1, num_threads=1, seed=0), dtr, num_boost_round=rounds)
    out3[f"{rounds} boosted trees x {leaves} leaves"] = (rounds * leaves, float(f1_at_val_threshold(b.predict(X))))
for k, (n, f) in out3.items():
    print(f"  {k:32s} about {n:5d} leaves   F1 {f:.3f}")
print("  the system's 3 rules: F1 0.725; 10 rules: 0.735")
json.dump({"banksim_bits_by_history": out1, "bands": bands, "deepcoder_by_length": out2, "banksim_f1_by_size": out3}, open("../results/diag18.json", "w"), indent=1)
