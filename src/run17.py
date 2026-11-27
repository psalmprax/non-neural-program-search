"""Study 17: BankSim (see banksim.py). Usage: python3 run17.py rules | seq | hybrid | all
Writes ../results/results17_{part}.json. Every choice is made on the validation period (steps 120-139) by
the rule stated next to it; the test period (140-179) is only scored."""
import os, sys, json, time
os.environ.setdefault("TN_MAXLEN", "7")
import numpy as np

import banksim as B

RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")
CACHE = os.path.join(os.path.dirname(B.CSV), "cache17")
os.makedirs(CACHE, exist_ok=True)
t0 = time.time()
d = B.load()
y = d.fraud.values.astype(bool)
per, cust = d.period.values, d.customer.values
TR, VA, TE = per == 0, per == 1, per == 2
print(f"# loaded {len(d)} payments in {time.time()-t0:.0f}s; frauds train/val/test {y[TR].sum()}/{y[VA].sum()}/{y[TE].sum()}", flush=True)


def counts(pred):
    return int((pred & y).sum()), int((pred & ~y).sum()), int((~pred & y).sum())


def f1_of(pred, mask):
    tp, fp, fn = counts(pred & mask)
    fn = int((~pred & y & mask).sum())
    return B.f1(tp, fp, fn)


def best_threshold(score, mask):
    """Threshold maximising F1 on the rows in mask (the validation period)."""
    from sklearn.metrics import precision_recall_curve
    p, r, t = precision_recall_curve(y[mask], score[mask])
    f = 2 * p * r / np.maximum(p + r, 1e-12)
    i = int(np.nanargmax(f[:-1]))
    return float(t[i])


def tabular(extra=None):
    import pandas as pd
    X = pd.DataFrame({c: d[c].astype("category").cat.codes for c in ("category", "merchant", "age", "gender")})
    for c in ("amount", "ratio", "n_prev", "new_cat", "new_merch", "gap"):
        X[c] = d[c].values
    if extra is not None:
        X[extra[0]] = extra[1]
    return X


def boosted(X, seed=0):
    import lightgbm as lgb
    cat = ["category", "merchant", "age", "gender"]
    dtr = lgb.Dataset(X[TR], y[TR], categorical_feature=cat, free_raw_data=False)
    dva = lgb.Dataset(X[VA], y[VA], categorical_feature=cat, reference=dtr)
    b = lgb.train(dict(objective="binary", learning_rate=0.05, num_leaves=31, min_data_in_leaf=50, feature_fraction=0.8,
                       bagging_fraction=0.8, bagging_freq=1, verbose=-1, num_threads=1, seed=seed),
                  dtr, num_boost_round=1000, valid_sets=[dva], callbacks=[lgb.early_stopping(50, verbose=False)])
    return b.predict(X, num_iteration=b.best_iteration)


def small_tree(X):
    import pandas as pd
    from sklearn.tree import DecisionTreeClassifier, export_text
    Xo = pd.get_dummies(X, columns=["category", "merchant", "age", "gender"]).astype(float)
    t = DecisionTreeClassifier(max_depth=3, random_state=0).fit(Xo[TR], y[TR])
    return t.predict_proba(Xo)[:, 1], export_text(t, feature_names=list(Xo.columns))


def rules_part(extra=None, tag="rules"):
    t1 = time.time()
    P, names = B.predicates(d, extra)
    rules, checked = B.learn_rules(P[:, TR], y[TR], max_rules=3, budget=5000)
    sets = [rules[:k] for k in (1, 2, 3)]
    val = [f1_of(B.apply_rules(P, s), VA) for s in sets]
    k = int(np.argmax(val)) + 1                                     # rule-set size chosen on validation F1
    pred = B.apply_rules(P, sets[k - 1])
    text = [" AND ".join(names[j] for j in conj) for conj in sets[k - 1]]
    print(f"# {tag}: {len(names)} conditions, {checked} candidate rules checked in {time.time()-t1:.0f}s; validation F1 by size {np.round(val, 3).tolist()} -> {k}", flush=True)
    for r in text:
        print(f"#   IF {r} THEN fraud", flush=True)
    return pred, text, {"val_f1_by_size": val, "size": k, "checked": checked, "n_conditions": len(names)}


def scorer_part(score, name):
    thr = best_threshold(score, VA)                                 # threshold chosen on validation F1
    return score >= thr, thr


def by_customer(preds):
    """Per-customer TP/FP/FN on the test period, for the customer bootstrap."""
    import pandas as pd
    ids, inv = np.unique(cust[TE], return_inverse=True)
    out = {}
    for k, p in preds.items():
        p = p[TE]
        yt = y[TE]
        out[k] = np.stack([np.bincount(inv, (p & yt).astype(float), len(ids)), np.bincount(inv, (p & ~yt).astype(float), len(ids)),
                           np.bincount(inv, (~p & yt).astype(float), len(ids))], 1)
    return out


def boot_diff(C, a, b, n=2000, seed=0):
    rng = np.random.default_rng(seed)
    nc = len(next(iter(C.values())))
    f = lambda m: 2 * m[..., 0] / np.maximum(2 * m[..., 0] + m[..., 1] + m[..., 2], 1)
    idx = rng.integers(0, nc, (n, nc))
    da = f(C[a][idx].sum(1))
    db = f(C[b][idx].sum(1))
    est = f(C[a].sum(0)) - f(C[b].sum(0))
    return float(est), float(np.percentile(da - db, 2.5)), float(np.percentile(da - db, 97.5))


def report(preds):
    out = {}
    for k, p in preds.items():
        tp, fp, fn = counts(p & TE)
        fn = int((~p & y & TE).sum())
        out[k] = {"precision": tp / max(tp + fp, 1), "recall": tp / max(tp + fn, 1), "f1": B.f1(tp, fp, fn), "tp": tp, "fp": fp, "fn": fn,
                  "val_f1": f1_of(p, VA)}
        print(f"{k:28s} test precision {out[k]['precision']:.3f} recall {out[k]['recall']:.3f} F1 {out[k]['f1']:.3f}   (validation F1 {out[k]['val_f1']:.3f})", flush=True)
    return out


what = sys.argv[1] if len(sys.argv) > 1 else "all"
if what in ("rules", "all"):
    X = tabular()
    rp, rtext, rinfo = rules_part()
    gb = boosted(X)
    gp, gthr = scorer_part(gb, "boosted")
    ts, ttext = small_tree(X)
    tpred, tthr = scorer_part(ts, "tree3")
    preds = {"rules (system search)": rp, "boosted trees": gp, "decision tree, depth 3": tpred}
    res = report(preds)
    C = by_customer(preds)
    r1 = boot_diff(C, "rules (system search)", "boosted trees")
    r1b = boot_diff(C, "rules (system search)", "decision tree, depth 3")
    v1 = "PASS" if r1[1] > -0.05 else ("FAIL" if r1[0] < -0.05 else "INCONCLUSIVE")
    v1b = "PASS" if r1b[1] > 0 else ("FAIL" if r1b[0] < 0 else "INCONCLUSIVE")
    print(f"R1 rules - boosted trees F1: {r1[0]:+.3f} ({r1[1]:+.3f} to {r1[2]:+.3f}) -> {v1}")
    print(f"R1b rules - depth-3 tree F1: {r1b[0]:+.3f} ({r1b[1]:+.3f} to {r1b[2]:+.3f}) -> {v1b}")
    from sklearn.metrics import average_precision_score, roc_auc_score
    print(f"boosted trees test AP {average_precision_score(y[TE], gb[TE]):.3f} AUC {roc_auc_score(y[TE], gb[TE]):.4f}")
    np.save(os.path.join(CACHE, "boosted.npy"), gb)
    json.dump({"metrics": res, "rules": rtext, "rule_info": rinfo, "tree3": ttext, "R1": r1, "R1_verdict": v1, "R1b": r1b, "R1b_verdict": v1b,
               "boosted_threshold": gthr, "tree3_threshold": tthr, "boosted_test_ap": float(average_precision_score(y[TE], gb[TE]))},
              open(os.path.join(RES, "results17_rules.json"), "w"), indent=1)

SEQ_MODELS = ["uni", "kn3", "kn4", "hmm32", "kraus8c", "kraus8c4", "gru32"]
QI = ["kraus8c", "kraus8c4"]          # purified state with 4 operators at D=8: D=12 would take hours per fold on this CPU


def streams(tok):
    """Per-customer token streams in time order, with the row index of each payment."""
    out, start = {}, 0
    cs = cust
    bounds = np.flatnonzero(np.r_[True, cs[1:] != cs[:-1], True])
    for a, b in zip(bounds[:-1], bounds[1:]):
        out[cs[a]] = (np.arange(a, b), tok[a:b])
    return out


def chunks(seqs, L=32):
    return [list(map(int, s[i:i + L])) for s in seqs for i in range(0, len(s), L) if len(s[i:i + L]) >= 4]


def seq_part():
    import seqmodels as SM
    tok, V = B.tokens(d)
    S = V + 1
    st = streams(tok)
    fold = d.groupby("customer", sort=False).fold.first()
    surprise = {m: np.full(len(d), np.nan) for m in SEQ_MODELS + ["kn4&" + q for q in QI]}
    info = {}
    for f in (0, 1):                                               # train on fold f, score the other fold (cross-fitted)
        own = [c for c in st if fold[c] == f]
        other = [c for c in st if fold[c] != f]
        rng = np.random.default_rng(17 + f)
        tr_seq = [st[c][1][TR[st[c][0]]] for c in own]
        ch = chunks(tr_seq)
        rng.shuffle(ch)
        va_ch, tr_ch = ch[:300], ch[300:1800]                     # 1,500 training chunks for the gradient-trained models
        M = {}
        for name in SEQ_MODELS:
            t1 = time.time()
            M[name] = SM.make(name, S, seed=f).fit(tr_ch if not name.startswith("kn") and name != "uni" else ch[300:], va_ch)
            info[f"{name}/fold{f}"] = {"fit_s": time.time() - t1, "n_params": int(M[name].n_params)}
            print(f"# fold {f} {name} fitted in {time.time()-t1:.0f}s", flush=True)
        for q in QI:
            M["kn4&" + q] = SM.Ensemble([M["kn4"], M[q]], "geo")
        for name, m in M.items():
            t1 = time.time()
            for c in other:
                rows, ts = st[c]
                s_ = m.start()
                out = np.empty(len(ts))
                for i, t in enumerate(ts):
                    p = m.dist(s_)
                    out[i] = -np.log(max(p[t], 1e-12))
                    s_ = m.step(s_, int(t))
                surprise[name][rows] = out
            print(f"# fold {f} {name} scored in {time.time()-t1:.0f}s", flush=True)
    np.savez(os.path.join(CACHE, "surprise.npz"), **{k.replace("&", "_AND_"): v for k, v in surprise.items()})
    from sklearn.metrics import average_precision_score, roc_auc_score
    res = {}
    for name, s_ in surprise.items():
        res[name] = {"val_ap": float(average_precision_score(y[VA], s_[VA])), "test_ap": float(average_precision_score(y[TE], s_[TE])),
                     "test_auc": float(roc_auc_score(y[TE], s_[TE]))}
        print(f"{name:18s} validation AP {res[name]['val_ap']:.3f}   test AP {res[name]['test_ap']:.3f} AUC {res[name]['test_auc']:.3f}", flush=True)
    best_qi = max(QI, key=lambda q: res[q]["val_ap"])                 # chosen on validation AP
    rng = np.random.default_rng(0)
    ids, inv = np.unique(cust[TE], return_inverse=True)
    boots = [np.flatnonzero(np.isin(inv, rng.integers(0, len(ids), len(ids)))) for _ in range(0)]

    def ap_diff(a, b, n=500):
        """Average-precision difference with a customer bootstrap (resampling customers with replacement)."""
        ya, sa, sb = y[TE], surprise[a][TE], surprise[b][TE]
        groups = [np.flatnonzero(inv == i) for i in range(len(ids))]
        est = average_precision_score(ya, sa) - average_precision_score(ya, sb)
        ds = []
        for _ in range(n):
            pick = np.concatenate([groups[i] for i in rng.integers(0, len(ids), len(ids))])
            ds.append(average_precision_score(ya[pick], sa[pick]) - average_precision_score(ya[pick], sb[pick]))
        return float(est), float(np.percentile(ds, 2.5)), float(np.percentile(ds, 97.5))
    tests = {}
    for label, (a, b) in {"S1 vs 4-gram": (best_qi, "kn4"), "S1 vs HMM": (best_qi, "hmm32"),
                          "S2 4-gram & QI vs 4-gram": ("kn4&" + best_qi, "kn4"), "recurrent net vs 4-gram": ("gru32", "kn4")}.items():
        g = ap_diff(a, b)
        v = ("PASS" if g[1] > 0 else ("FAIL" if g[0] < 0 else "INCONCLUSIVE")) if label.startswith("S") else ""
        tests[label] = {"a": a, "b": b, "diff": g, "verdict": v}
        print(f"{label} ({a} - {b}) AP: {g[0]:+.3f} ({g[1]:+.3f} to {g[2]:+.3f}) {v}", flush=True)
    json.dump({"models": res, "best_quantum_inspired": best_qi, "tests": tests, "info": info, "token": "category x amount quartile (60 symbols)"},
              open(os.path.join(RES, "results17_seq.json"), "w"), indent=1)


if what in ("seq", "all"):
    seq_part()


def hybrid_part(force=None, out="results17_hybrid.json", score_file="surprise.npz"):
    """Part C: the best sequence-surprise score (highest validation AP among all sequence models) as a condition
    for the rules (H-a) and as a feature for boosted trees (H-b). Metric: test F1, thresholds from validation."""
    S = json.load(open(os.path.join(RES, "results17_seq.json")))
    best = force or max(S["models"], key=lambda k: S["models"][k]["val_ap"])
    z = np.load(os.path.join(CACHE, score_file))
    sc = z[best.replace("&", "_AND_")]
    from sklearn.metrics import average_precision_score as _ap
    print(f"# sequence score used: {best} (validation AP {_ap(y[VA], sc[VA]):.3f})", flush=True)
    R = json.load(open(os.path.join(RES, "results17_rules.json")))
    rp0, _, _ = rules_part(tag="rules without surprise (as part A)")
    rp1, text1, info1 = rules_part(extra=("sequence surprise", sc), tag="rules with surprise")
    gb0 = np.load(os.path.join(CACHE, "boosted.npy"))
    gb1 = boosted(tabular(extra=("surprise", sc)))
    g0, _ = scorer_part(gb0, "boosted")
    g1, _ = scorer_part(gb1, "boosted+surprise")
    preds = {"rules": rp0, "rules + surprise": rp1, "boosted trees": g0, "boosted trees + surprise": g1}
    res = report(preds)
    C = by_customer(preds)
    ha = boot_diff(C, "rules + surprise", "rules")
    hb = boot_diff(C, "boosted trees + surprise", "boosted trees")
    va_ = "PASS" if ha[1] > 0 else ("FAIL" if ha[0] < 0 else "INCONCLUSIVE")
    vb_ = "PASS" if hb[1] > 0 else ("FAIL" if hb[0] < 0 else "INCONCLUSIVE")
    from sklearn.metrics import average_precision_score
    print(f"H-a rules + surprise - rules F1: {ha[0]:+.3f} ({ha[1]:+.3f} to {ha[2]:+.3f}) -> {va_}")
    print(f"H-b boosted + surprise - boosted F1: {hb[0]:+.3f} ({hb[1]:+.3f} to {hb[2]:+.3f}) -> {vb_}; test AP "
          f"{average_precision_score(y[TE], gb1[TE]):.3f} against {average_precision_score(y[TE], gb0[TE]):.3f}")
    json.dump({"best_sequence_score": best, "metrics": res, "rules_with_surprise": text1, "rule_info": info1, "Ha": ha, "Ha_verdict": va_,
               "Hb": hb, "Hb_verdict": vb_, "boosted_ap": [float(average_precision_score(y[TE], gb0[TE])), float(average_precision_score(y[TE], gb1[TE]))]},
              open(os.path.join(RES, out), "w"), indent=1)


if what in ("hybrid", "all"):
    hybrid_part()
if what == "hybrid-explore":                                       # exploratory: the purified-state score instead
    hybrid_part(force=sys.argv[2], out=f"results17_hybrid_explore_{sys.argv[2]}.json")
if what == "hybrid-18":                                            # study 18: the context mixer's surprise (run18.py fraud)
    hybrid_part(force=sys.argv[2], out=f"results18_hybrid_{sys.argv[2]}.json", score_file="surprise18.npz")
