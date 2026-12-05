"""Checks on the two synthetic benchmarks of commit 28761d7 (context-mixer cascade, offline tabular):
  1. re-run them and compare with the committed JSON;
  2. cascade: a detector with no model at all (flag a symbol the entity never produced in training);
  3. tabular: the same LightGBM baseline plus three per-customer history features written in pandas."""
# Part of the check of commit 28761d7 (docs/check_28761d7.md). It ran against that commit; later commits change some of the
# interfaces it calls. Outputs: results/check_28761d7/ (set NNPS_CHECK_OUT to write elsewhere).
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
REPO = _os.path.normpath(_os.path.join(_HERE, "..", ".."))
SRC = _os.path.join(REPO, "src")
WORK = _os.environ.get("NNPS_CHECK_OUT", _os.path.join(REPO, "results", "check_28761d7"))
import json, sys, warnings
sys.path.insert(0, SRC)
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, lightgbm as lgb
from sklearn.metrics import average_precision_score, f1_score
import cmx_cascade as CC, offline_tabular as OT

R = REPO + "/results/"
out = {}

# ---------------------------------------------------------------- 1. re-run
def flat(d, p=""):
    o = {}
    for k, v in d.items():
        if isinstance(v, dict): o.update(flat(v, p + k + "."))
        else: o[p + k] = v
    return o
SPEED = ("sec", "tok_per_sec", "ms_per_row", "seconds")
for name, fn in (("cmx_cascade_bench", CC.benchmark_cascade), ("offline_tabular_bench", OT.benchmark_offline_tabular)):
    a, b = flat(json.load(open(R + name + ".json"))), flat(fn())
    keys = [k for k in a if not any(s in k for s in SPEED)]
    diff = {k: (a[k], b.get(k)) for k in keys if a[k] != b.get(k)}
    out["rerun " + name] = {"fields compared (timings left out)": len(keys), "fields that differ": diff}
    print(name, "fields compared:", len(keys), "differ:", diff)

# ---------------------------------------------------------------- 2. cascade: no-model detector
train_s, test_s, labels = CC.make_synthetic_log_streams(n_entities=100, train_len=300, test_len=300, anomaly_rate=0.002, seed=42)
tp = fp = fn = 0
gseen = {s for e in train_s for s in train_s[e][0]}
tp2 = fp2 = fn2 = 0
for e in train_s:
    seen = set(train_s[e][0])
    pred = np.array([s not in seen for s in test_s[e][0]]); y = labels[e] == 1
    tp += int((pred & y).sum()); fp += int((pred & ~y).sum()); fn += int((~pred & y).sum())
    pred2 = np.array([s not in gseen for s in test_s[e][0]])
    tp2 += int((pred2 & y).sum()); fp2 += int((pred2 & ~y).sum()); fn2 += int((~pred2 & y).sum())
f1 = lambda tp, fp, fn: round(2 * tp / max(1, 2 * tp + fp + fn), 4)
committed = json.load(open(R + "cmx_cascade_bench.json"))
out["cascade anomaly detection, F1"] = {
    "anomalies in the test streams": tp + fn,
    "set lookup: symbol the entity never produced in training": {"tp": tp, "fp": fp, "fn": fn, "f1": f1(tp, fp, fn)},
    "set lookup: symbol no entity produced in training": {"tp": tp2, "fp": fp2, "fn": fn2, "f1": f1(tp2, fp2, fn2)},
    "committed, context mixer without aux": committed["no_aux"]["anomaly_f1"],
    "committed, context mixer with semantic aux": committed["with_semantic_aux"]["anomaly_f1"],
    "largest normal symbol / smallest anomaly symbol": [max(gseen), min(s for e in test_s for s, y in zip(test_s[e][0], labels[e]) if y)],
}
print(json.dumps(out["cascade anomaly detection, F1"], indent=1))

# poisoning demo: the same lookup on the attack streams (rebuilt as in benchmark_poisoning_resistance)
tr, _, _ = CC.make_synthetic_log_streams(n_entities=20, train_len=250, test_len=10, anomaly_rate=0.0, seed=11)
gs = sorted({s for a, _ in tr.values() for s in a})
hit = tot = 0
for e, (a, _) in tr.items():
    used = set(a); other = [s for s in gs if s not in used]
    atk = max(other, key=lambda s: min(bin(s ^ u).count("1") for u in used))
    hit += 25 * (atk not in used); tot += 25
out["poisoning demo"] = {"attack events flagged by the per-entity set lookup": f"{hit}/{tot}",
                         "committed recall, gated": committed["poisoning_resistance"]["gated_readonly"]["attack_recall_all"],
                         "committed recall, ungated": committed["poisoning_resistance"]["ungated_mode4"]["attack_recall_all"]}
print(out["poisoning demo"])

# ---------------------------------------------------------------- 3. tabular: baseline with customer history
def fit_eval(X, y, tr, va, te):                         # the same model and threshold rule as offline_tabular.fit_eval
    X = np.asarray(X, dtype=np.float32)
    clf = lgb.LGBMClassifier(n_estimators=120, num_leaves=15, learning_rate=0.05, random_state=0, verbose=-1)
    clf.fit(X[tr], y[tr])
    p_va = clf.predict_proba(X[va])[:, 1]
    best_thr, best_f1 = 0.5, -1.0
    for thr in np.linspace(0.05, 0.95, 37):
        s = f1_score(y[va], p_va >= thr, zero_division=0)
        if s > best_f1: best_f1, best_thr = s, float(thr)
    p_te = clf.predict_proba(X[te])[:, 1]
    return round(float(average_precision_score(y[te], p_te)), 4), round(float(f1_score(y[te], p_te >= best_thr, zero_division=0)), 4), p_te

def one(seed):
    rows = OT.make_dirty_enterprise_table(n_customers=220, rows_per_cust=36, seed=seed)
    periods = np.array([r["period"] for r in rows]); y = np.array([r["y"] for r in rows])
    tr, va, te = periods == 0, periods == 1, periods == 2
    _, X_std = OT.build_standard_baseline_features(rows, tr)
    # the commit's arm, rebuilt exactly as in benchmark_offline_tabular
    ext = OT.synthesize_column_extractors(rows)
    cats_str = [ext["memo"]["run"]([r["raw_memo"]]) or "" for r in rows]
    amts = np.array([float((ext["amt"]["run"]([r["raw_amt"]]) or "0").replace(",", "")) for r in rows], dtype=np.float32)
    days = np.array([int(ext["day"]["run"]([r["raw_date"]]) or "0") for r in rows], dtype=np.float32)
    vocab = {c: i for i, c in enumerate(sorted({cats_str[i] for i in range(len(rows)) if tr[i]}))}
    cat_ids = np.array([vocab.get(c, len(vocab)) for c in cats_str], dtype=np.int32)
    qs = np.quantile(amts[tr], [0.25, 0.5, 0.75])
    toks = np.clip(cat_ids * 4 + np.searchsorted(qs, amts, side="right"), 0, 63).astype(np.int32)
    s1, _ = OT.crossfit_cmx_surprise(rows, toks, periods, nbits=6, hbits=14, lbits=6)
    s2, _ = OT.crossfit_cmx_surprise(rows, np.clip(cat_ids, 0, 7).astype(np.int32), periods, nbits=3, hbits=12, lbits=6)
    step = np.array([r["step"] for r in rows], dtype=np.float32)
    lm = np.array([r["len_memo"] for r in rows], dtype=np.float32); la = np.array([r["len_amt"] for r in rows], dtype=np.float32)
    X_cmx = np.column_stack([step, lm, la, cat_ids, amts, days, s1, s2])
    # the baseline plus per-customer history, each value from the customer's earlier rows only
    df = pd.DataFrame(rows)                              # rows are already in customer, step order
    df["cat"] = df["raw_memo"].str.extract(r"POS:([A-Z]+)-")[0]
    df["amt"] = df["raw_amt"].str.replace(r"[^0-9.\-]", "", regex=True).astype(float)
    g = df.groupby("customer", sort=False)
    df["n_prev"] = g.cumcount()
    df["cat_prev"] = df.groupby(["customer", "cat"], sort=False).cumcount()          # earlier rows of this customer in this category
    df["cat_share"] = df["cat_prev"] / df["n_prev"].clip(lower=1)
    mean_prev = (g["amt"].cumsum() - df["amt"]) / df["n_prev"].clip(lower=1)
    df["amt_ratio"] = np.where(df["n_prev"] > 0, df["amt"] / mean_prev.clip(lower=1e-9), 1.0)
    X_hist = np.column_stack([X_std, df[["cat_prev", "cat_share", "amt_ratio"]].to_numpy()])
    a_std = fit_eval(X_std, y, tr, va, te); a_cmx = fit_eval(X_cmx, y, tr, va, te); a_hist = fit_eval(X_hist, y, tr, va, te)
    # paired bootstrap over customers for the AP difference (context mixer arm - baseline with history)
    cust = np.array([r["customer"] for r in rows])[te]; yt = y[te]
    ids = np.unique(cust); groups = [np.flatnonzero(cust == c) for c in ids]
    rng = np.random.default_rng(seed); ds = []
    for _ in range(1000):
        pick = np.concatenate([groups[i] for i in rng.integers(0, len(ids), len(ids))])
        if yt[pick].any() and not yt[pick].all():
            ds.append(average_precision_score(yt[pick], a_cmx[2][pick]) - average_precision_score(yt[pick], a_hist[2][pick]))
    return {"seed": seed, "test rows": int(te.sum()), "test fraud": int(yt.sum()),
            "AP baseline (commit)": a_std[0], "AP sx+cmx (commit)": a_cmx[0], "AP baseline + history": a_hist[0],
            "F1 baseline (commit)": a_std[1], "F1 sx+cmx (commit)": a_cmx[1], "F1 baseline + history": a_hist[1],
            "AP: sx+cmx - (baseline + history)": [round(a_cmx[0] - a_hist[0], 4), round(float(np.percentile(ds, 2.5)), 4), round(float(np.percentile(ds, 97.5)), 4)]}

tab = [one(s) for s in (7, 8, 9, 10, 11)]
for r in tab: print(r)
mean = lambda k: round(float(np.mean([r[k] for r in tab])), 4)
out["tabular, 5 generator seeds (7 is the commit's)"] = {"per seed": tab, "mean AP": {k: mean(k) for k in ("AP baseline (commit)", "AP sx+cmx (commit)", "AP baseline + history")},
                                                         "mean F1": {k: mean(k) for k in ("F1 baseline (commit)", "F1 sx+cmx (commit)", "F1 baseline + history")}}
print(json.dumps({k: v for k, v in out["tabular, 5 generator seeds (7 is the commit's)"].items() if k != "per seed"}, indent=1))
json.dump(out, open(WORK + "/check_synth.json", "w"), indent=1)
