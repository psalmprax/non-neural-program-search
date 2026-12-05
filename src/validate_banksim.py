"""Real-world validation on BankSim (Studies 17-18):
  Part 1 (Sequence Modeling, Study 18 protocol):
    Runs `cmx_score_base` (integer residual context mixing in `cmx.c` v2) on top of:
      - Study 18's GRU-64 next-token probabilities (`gru_char.predict_probs`, zero-padded 60 -> 64), and
      - A purely non-neural causal LightGBM multiclass next-token base model,
    comparing test-period bits/token against standalone GRU-64, standalone LightGBM, and plain CMX.

  Part 2 (Fraud Detection, Studies 17-18 protocol):
    Evaluates `banksim.learn_decision_list` (ordered decision list with directed benign-enrichment
    local & global `AND NOT` exception carving) with and without cross-fitted `cmx_score_base` /
    anomaly-safe `score_gated` surprise, against Study 17's `learn_rules`, a depth-3 decision tree, a
    decision tree with as many conditions as the list, and LightGBM (customer-clustered bootstrap 95% CIs).

  Exploratory: the test period was used by studies 17 and 18. First run: docs/check_28761d7.md.

Usage:
  python3 src/validate_banksim.py --check-only
  python3 src/validate_banksim.py --part all
  python3 src/validate_banksim.py --part seq --train-gru --gru-budget 600
  python3 src/validate_banksim.py --part fraud
  python3 src/validate_banksim.py --synthetic-smoke
"""
import argparse
import importlib.util
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import banksim as B  # noqa: E402
import cmx  # noqa: E402

RES = os.path.join(HERE, "..", "results")
CACHE18 = os.environ.get("NNPS_CACHE18", "/home/claude/data/cache18")
LN2 = float(np.log(2.0))


def _has_pkg(name):
    return importlib.util.find_spec(name) is not None


def preflight(csv_path=None, cache18=None):
    csv_p = csv_path or B.CSV
    c18 = cache18 or CACHE18
    gru_params = os.path.join(c18, "B_gru64_params.npz")
    b_npz = os.path.join(c18, "B.npz")
    return {
        "banksim_csv": csv_p,
        "banksim_csv_exists": os.path.isfile(csv_p),
        "cache18_dir": c18,
        "cache18_B_npz_exists": os.path.isfile(b_npz),
        "cache18_gru64_params_exists": os.path.isfile(gru_params),
        "packages": {p: _has_pkg(p) for p in ("numpy", "pandas", "lightgbm", "sklearn", "jax")},
    }


def _pad_probs(probs, nbits=6):
    """Ensure finite non-negative row-normalized (N, 2**nbits) float32 probabilities for cmx_score_base."""
    v_out = 1 << nbits
    arr = np.asarray(probs, dtype=np.float64)
    arr = np.where(np.isfinite(arr) & (arr > 0.0), arr, 0.0)
    sums = arr.sum(axis=1, keepdims=True)
    arr = np.where(sums > 0.0, arr / np.where(sums > 0.0, sums, 1.0), 1.0 / arr.shape[1])
    if arr.shape[1] == v_out:
        return arr.astype(np.float32)
    if arr.shape[1] > v_out:
        raise ValueError(f"Base model vocab {arr.shape[1]} exceeds 2**nbits={v_out}")
    out = np.zeros((arr.shape[0], v_out), dtype=np.float32)
    out[:, :arr.shape[1]] = arr.astype(np.float32)
    return out


def _bits_from_probs(probs, tok):
    p = np.asarray(probs, dtype=np.float64)[np.arange(len(tok)), tok]
    return -np.log2(np.clip(p, 1e-12, 1.0))


def boot_bits(diff_bits, customers, n=2000, seed=0):
    """Customer-clustered bootstrap for mean bits/token difference (positive => second model lower bits)."""
    u, inv = np.unique(customers, return_inverse=True)
    s = np.bincount(inv, weights=diff_bits)
    c = np.bincount(inv).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(u), (n, len(u)))
    b = s[idx].sum(1) / np.maximum(c[idx].sum(1), 1.0)
    est = float(s.sum() / max(c.sum(), 1.0))
    return round(est, 5), [round(float(np.percentile(b, 2.5)), 5), round(float(np.percentile(b, 97.5)), 5)]


def boot_f1_diff(preds_map, y_mask, cust_mask, a, b, n=2000, seed=0):
    """Customer-clustered bootstrap for test F1 difference (a - b), matching run17.py."""
    ids, inv = np.unique(cust_mask, return_inverse=True)
    C = {}
    for k in (a, b):
        p = np.asarray(preds_map[k], dtype=bool)
        C[k] = np.stack([
            np.bincount(inv, (p & y_mask).astype(float), len(ids)),
            np.bincount(inv, (p & ~y_mask).astype(float), len(ids)),
            np.bincount(inv, (~p & y_mask).astype(float), len(ids)),
        ], axis=1)
    rng = np.random.default_rng(seed)
    f = lambda m: 2.0 * m[..., 0] / np.maximum(2.0 * m[..., 0] + m[..., 1] + m[..., 2], 1.0)
    idx = rng.integers(0, len(ids), (n, len(ids)))
    da = f(C[a][idx].sum(1))
    db = f(C[b][idx].sum(1))
    est = float(f(C[a].sum(0)) - f(C[b].sum(0)))
    return round(est, 4), [round(float(np.percentile(da - db, 2.5)), 4), round(float(np.percentile(da - db, 97.5)), 4)]


def boot_ap_diff(sa, sb, y_mask, cust_mask, n=500, seed=0):
    """Customer-clustered bootstrap for test AP difference (sa - sb), matching run17.py."""
    from sklearn.metrics import average_precision_score
    ids, inv = np.unique(cust_mask, return_inverse=True)
    groups = [np.flatnonzero(inv == i) for i in range(len(ids))]
    est = float(average_precision_score(y_mask, sa) - average_precision_score(y_mask, sb))
    rng = np.random.default_rng(seed)
    ds = []
    for _ in range(n):
        pick = np.concatenate([groups[i] for i in rng.integers(0, len(ids), len(ids))])
        if y_mask[pick].any() and (~y_mask[pick]).any():
            ds.append(average_precision_score(y_mask[pick], sa[pick]) - average_precision_score(y_mask[pick], sb[pick]))
    if not ds:
        return round(est, 4), [round(est, 4), round(est, 4)]
    return round(est, 4), [round(float(np.percentile(ds, 2.5)), 4), round(float(np.percentile(ds, 97.5)), 4)]


def make_synthetic_banksim(n_customers=120, n_steps=180, seed=17):
    """In-memory synthetic BankSim-shaped DataFrame strictly for `--synthetic-smoke` sanity checks."""
    import pandas as pd
    rng = np.random.default_rng(seed)
    cats = [f"es_cat{i}" for i in range(15)]
    merchs = [f"M{i:04d}" for i in range(25)]
    ages = ["1", "2", "3", "4", "5"]
    genders = ["M", "F"]
    rows = []
    for cid in range(n_customers):
        cname = f"C{100000 + cid}"
        age = ages[cid % len(ages)]
        gender = genders[cid % 2]
        fav_cats = rng.choice(cats, size=3, replace=False)
        fav_m = rng.choice(merchs[:20], size=3, replace=False)
        step = 0
        for _ in range(rng.integers(55, 110)):
            step += int(rng.integers(1, 3))
            if step >= n_steps:
                break
            is_fraud = bool(rng.random() < 0.03)
            if is_fraud:
                cat = cats[int(rng.choice([12, 13, 14]))]
                merch = merchs[int(rng.choice([21, 22, 23, 24]))]
                amt = float(rng.uniform(240.0, 750.0))
            else:
                # Deliberate high-amount benign exception (cat0/M0000) to exercise AND NOT exception carving
                if rng.random() < 0.04:
                    cat = cats[0]
                    merch = merchs[0]
                    amt = float(rng.uniform(250.0, 400.0))
                else:
                    cat = str(rng.choice(fav_cats, p=[0.6, 0.25, 0.15]))
                    merch = str(rng.choice(fav_m, p=[0.6, 0.25, 0.15]))
                    amt = float(rng.uniform(5.0, 95.0))
            rows.append((step, cname, age, gender, "28007", merch, "28007", cat, round(amt, 2), int(is_fraud)))
    d = pd.DataFrame(rows, columns=["step", "customer", "age", "gender", "zipcodeOri", "merchant", "zipMerchant", "category", "amount", "fraud"])
    d["row"] = np.arange(len(d))
    d = d.sort_values(["customer", "step", "row"], kind="stable").reset_index(drop=True)
    g = d.groupby("customer", sort=False)
    d["n_prev"] = g.cumcount()
    csum = g["amount"].cumsum() - d["amount"]
    d["mean_prev"] = np.where(d["n_prev"] > 0, csum / d["n_prev"].clip(lower=1), np.nan)
    d["ratio"] = np.where(d["n_prev"] > 0, d["amount"] / d["mean_prev"], 1.0)
    d["new_cat"] = (~d.duplicated(["customer", "category"])).astype(int) * (d["n_prev"] > 0)
    d["new_merch"] = (~d.duplicated(["customer", "merchant"])).astype(int) * (d["n_prev"] > 0)
    d["gap"] = (d["step"] - g["step"].shift(1)).fillna(-1)
    d["period"] = np.where(d["step"] < B.TRAIN_END, 0, np.where(d["step"] < B.VAL_END, 1, 2))
    d["fold"] = d["customer"].map(lambda c: int(c[1:]) % 2)
    return d


def build_stream_from_df(d):
    """Build exact Study 18 per-customer boundary-delimited stream (-1 before each customer) from BankSim DataFrame."""
    tok, V = B.tokens(d)
    cust, per = d.customer.values, d.period.values
    start = np.flatnonzero(np.r_[True, cust[1:] != cust[:-1]])
    n = len(d) + len(start)
    S = np.full(n, -1, dtype=np.int32)
    P = np.full(n, -1, dtype=np.int8)
    C = np.full(n, -1, dtype=np.int32)
    R = np.full(n, -1, dtype=np.int64)
    F = np.full(n, -1, dtype=np.int8)
    Y = np.zeros(n, dtype=bool)
    pos = np.arange(len(d)) + np.searchsorted(start, np.arange(len(d)), side="right")
    S[pos], P[pos], R[pos], F[pos], Y[pos] = tok, per, np.arange(len(d)), d.fold.values, d.fraud.values.astype(bool)
    C[pos] = np.searchsorted(start, np.arange(len(d)), side="right") - 1
    return {"S": S, "period": P, "customer": C, "row": R, "V": int(V), "fold": F, "fraud": Y, "tok": tok}


def causal_next_token_features(d, tok, V):
    """Strictly causal features available BEFORE observing payment t (zero leakage of tok[t]/category[t]/amount[t])."""
    import pandas as pd
    n = len(d)
    cust = d.customer.values
    same1 = np.r_[False, cust[1:] == cust[:-1]]
    same2 = np.r_[False, False, cust[2:] == cust[:-2]]
    same3 = np.r_[False, False, False, cust[3:] == cust[:-3]]
    same4 = np.r_[False, False, False, False, cust[4:] == cust[:-4]]

    def lag(arr, k, mask, fill):
        out = np.full(n, fill, dtype=arr.dtype)
        out[k:] = np.where(mask[k:], arr[:-k], fill)
        return out

    tok_miss = int(V)
    cat_miss = int((V + 3) // 4)
    q_miss = 4
    tok_i = np.asarray(tok, dtype=np.int32)
    cat_i = (tok_i >> 2).astype(np.int32)
    amt_q = (tok_i & 3).astype(np.int32)
    prev_amt = lag(d.amount.values.astype(np.float64), 1, same1, fill=np.nan)
    prev_gap = lag(d.gap.values.astype(np.float64), 1, same1, fill=-1.0)
    t1 = lag(tok_i, 1, same1, fill=tok_miss)
    t2 = lag(tok_i, 2, same2, fill=tok_miss)
    t3 = lag(tok_i, 3, same3, fill=tok_miss)
    t4 = lag(tok_i, 4, same4, fill=tok_miss)
    c1 = lag(cat_i, 1, same1, fill=cat_miss)
    c2 = lag(cat_i, 2, same2, fill=cat_miss)
    c3 = lag(cat_i, 3, same3, fill=cat_miss)
    q1 = lag(amt_q, 1, same1, fill=q_miss)
    q2 = lag(amt_q, 2, same2, fill=q_miss)

    X = pd.DataFrame({
        "age": d["age"].astype("category").cat.codes.astype(np.int32),
        "gender": d["gender"].astype("category").cat.codes.astype(np.int32),
        "n_prev": d["n_prev"].values.astype(np.int32),
        "mean_prev": d["mean_prev"].values.astype(np.float64),
        "prev_amt": prev_amt,
        "prev_gap": prev_gap,
        "t1": t1, "t2": t2, "t3": t3, "t4": t4,
        "c1": c1, "c2": c2, "c3": c3,
        "q1": q1, "q2": q2,
        "same_c12": ((c1 < cat_miss) & (c1 == c2)).astype(np.int8),
        "same_t12": ((t1 < tok_miss) & (t1 == t2)).astype(np.int8),
    })
    return X


def fit_predict_lgb_next_token(X, tok, V, tr_mask, va_mask, seed=18, num_boost_round=300):
    """Train a strictly causal multiclass LightGBM next-token predictor on `tr_mask` and return (N, V) probabilities."""
    import lightgbm as lgb
    cat_cols = ["age", "gender", "t1", "t2", "t3", "t4", "c1", "c2", "c3", "q1", "q2"]
    dtr = lgb.Dataset(X[tr_mask], tok[tr_mask], categorical_feature=cat_cols, free_raw_data=False)
    callbacks = []
    valid_sets = []
    if va_mask is not None and va_mask.any():
        dva = lgb.Dataset(X[va_mask], tok[va_mask], categorical_feature=cat_cols, reference=dtr)
        valid_sets = [dva]
        callbacks = [lgb.early_stopping(30, verbose=False)]
    params = dict(
        objective="multiclass",
        num_class=int(V),
        learning_rate=0.08,
        num_leaves=31,
        min_data_in_leaf=50,
        feature_fraction=0.8,
        bagging_fraction=0.8,
        bagging_freq=1,
        verbose=-1,
        num_threads=1,
        seed=seed,
    )
    booster = lgb.train(params, dtr, num_boost_round=num_boost_round, valid_sets=valid_sets, callbacks=callbacks)
    best_it = booster.best_iteration if booster.best_iteration and booster.best_iteration > 0 else num_boost_round
    probs = booster.predict(X, num_iteration=best_it)
    return np.asarray(probs, dtype=np.float32)


def run_cmx_sequence(tok, per, cust_id, base_p64=None, nbits=6, hbits=20, lbits=8, limit_g=255, limit_l=60, lr=6):
    """Run Study 18 / cmx_banksim.py protocol: train on period==0 (mode=7), freeze shared model (mode=4) for val & test."""
    starts = np.flatnonzero(np.r_[True, cust_id[1:] != cust_id[:-1]])
    ends = np.r_[starts[1:], len(cust_id)]
    m = cmx.CMX(nbits=nbits, hbits=hbits, lbits=lbits, limit_g=limit_g, limit_l=limit_l, lr=lr)

    t0 = time.process_time()
    ents = {}
    for a, b in zip(starts, ends):
        mask0 = per[a:b] == 0
        seg = tok[a:b][mask0]
        e = m.entity()
        if len(seg):
            bp = None if base_p64 is None else base_p64[a:b][mask0]
            _, e = m.score(e, seg, mode=7, base_p=bp)
        ents[int(cust_id[a])] = e
    t_train = time.process_time() - t0

    costs = np.zeros(len(tok), dtype=np.float64)
    t0 = time.process_time()
    for a, b in zip(starts, ends):
        e = ents[int(cust_id[a])]
        for p_idx in (1, 2):
            rel = np.flatnonzero(per[a:b] == p_idx)
            if len(rel):
                idx = a + rel
                bp = None if base_p64 is None else base_p64[idx]
                c, e = m.score(e, tok[idx], mode=4, base_p=bp)
                costs[idx] = c
    t_score = time.process_time() - t0
    return costs, {"train_cpu_s": round(t_train, 2), "score_cpu_s": round(t_score, 2), "entity_bytes": m.esize}


def run_cmx_crossfit_surprise(tok, per, cust_id, fold, base_p64_by_fold=None, nbits=6, hbits=20, lbits=8,
                              limit_g=255, limit_l=60, lr=6, gate_quantile=0.95):
    """Strict Study 17/18 2-fold customer cross-fitting for fraud surprise (both standard mode=4 and anomaly-safe gated)."""
    starts = np.flatnonzero(np.r_[True, cust_id[1:] != cust_id[:-1]])
    ends = np.r_[starts[1:], len(cust_id)]
    cust_fold = np.array([int(fold[a]) for a in starts])

    surp_std = np.zeros(len(tok), dtype=np.float64)
    surp_gated = np.zeros(len(tok), dtype=np.float64)
    gate_thrs = {}

    for f in (0, 1):
        bp64 = None if base_p64_by_fold is None else base_p64_by_fold[f]
        m = cmx.CMX(nbits=nbits, hbits=hbits, lbits=lbits, limit_g=limit_g, limit_l=limit_l, lr=lr)
        tr_costs = []
        for idx_c, (a, b) in enumerate(zip(starts, ends)):
            if cust_fold[idx_c] != f:
                continue
            mask0 = per[a:b] == 0
            seg = tok[a:b][mask0]
            if len(seg):
                bp = None if bp64 is None else bp64[a:b][mask0]
                c, _ = m.score(m.entity(), seg, mode=7, base_p=bp)
                tr_costs.append(c)
        thr = float(np.quantile(np.concatenate(tr_costs), gate_quantile)) if tr_costs else 8.0
        gate_thrs[f"fold{f}"] = round(thr, 4)

        for idx_c, (a, b) in enumerate(zip(starts, ends)):
            if cust_fold[idx_c] == f:
                continue
            seg = tok[a:b]
            bp = None if bp64 is None else bp64[a:b]
            c_std, _ = m.score(m.entity(), seg, mode=4, base_p=bp)
            c_gat, _, _ = m.score_gated(m.entity(), seg, mode=4, max_bits=thr, base_p=bp)
            surp_std[a:b] = c_std
            surp_gated[a:b] = c_gat

    return surp_std, surp_gated, gate_thrs


def run_seq_part(d, st, args):
    """Part 1: Sequence bits/token validation of cmx_score_base on top of Study 18 GRU and LightGBM."""
    tok = st["tok"]
    V = st["V"]
    per = d.period.values
    cust_id = d["customer"].astype("category").cat.codes.values
    va, te = per == 1, per == 2
    nbits = 6
    out = {"tokens": {"train": int((per == 0).sum()), "validation": int(va.sum()), "test": int(te.sum())}, "models": {}, "tests": {}}
    bits_te = {}

    # 1. Plain CMX (baseline reproducing cmx_banksim.py)
    c_plain, meta_plain = run_cmx_sequence(tok, per, cust_id, base_p64=None, nbits=nbits, hbits=args.hbits)
    out["models"]["cmx_plain"] = {
        "val_bits": round(float(c_plain[va].mean()), 5),
        "test_bits": round(float(c_plain[te].mean()), 5),
        **meta_plain,
    }
    bits_te["cmx_plain"] = c_plain[te]
    print(f"[seq] cmx_plain          val={c_plain[va].mean():.4f}  test={c_plain[te].mean():.4f} bits/tok", flush=True)

    # 2. Purely non-neural LightGBM next-token base model + cmx_score_base
    if _has_pkg("lightgbm"):
        t0 = time.perf_counter()
        X_nt = causal_next_token_features(d, tok, V)
        lgb_p = fit_predict_lgb_next_token(X_nt, tok, V, per == 0, va, seed=18, num_boost_round=args.lgb_rounds)
        lgb_b = _bits_from_probs(lgb_p, tok)
        lgb_sec = round(time.perf_counter() - t0, 2)
        out["models"]["lgb_next_token"] = {
            "val_bits": round(float(lgb_b[va].mean()), 5),
            "test_bits": round(float(lgb_b[te].mean()), 5),
            "fit_score_wall_s": lgb_sec,
        }
        bits_te["lgb_next_token"] = lgb_b[te]
        print(f"[seq] lgb_next_token     val={lgb_b[va].mean():.4f}  test={lgb_b[te].mean():.4f} bits/tok ({lgb_sec}s)", flush=True)

        lgb_p64 = _pad_probs(lgb_p, nbits=nbits)
        best_lgb_cmx = None
        for lr in (2, 6):
            c_res, meta_res = run_cmx_sequence(tok, per, cust_id, base_p64=lgb_p64, nbits=nbits, hbits=args.hbits, lr=lr)
            vb = float(c_res[va].mean())
            if best_lgb_cmx is None or vb < best_lgb_cmx[0]:
                best_lgb_cmx = (vb, lr, c_res, meta_res)
        _, best_lr, c_lgb_cmx, meta_lgb_cmx = best_lgb_cmx
        out["models"]["cmx_base_lgb"] = {
            "val_bits": round(float(c_lgb_cmx[va].mean()), 5),
            "test_bits": round(float(c_lgb_cmx[te].mean()), 5),
            "selected_lr": best_lr,
            **meta_lgb_cmx,
        }
        bits_te["cmx_base_lgb"] = c_lgb_cmx[te]
        print(f"[seq] cmx_base(lgb,lr={best_lr}) val={c_lgb_cmx[va].mean():.4f}  test={c_lgb_cmx[te].mean():.4f} bits/tok", flush=True)

    # 3. Study 18 GRU-64 + cmx_score_base (uses cached B_gru64_params.npz or trains if --train-gru)
    gru_path = os.path.join(args.cache18, "B_gru64_params.npz")
    gru_P = None
    if not args.synthetic_smoke and os.path.isfile(gru_path) and _has_pkg("jax"):
        gru_P = dict(np.load(gru_path))
        print(f"[seq] loaded cached Study 18 GRU params from {gru_path}", flush=True)
    elif args.train_gru and _has_pkg("jax"):
        import gru_char as G
        S_all, P_all = st["S"], st["period"]
        tr_s = S_all[(P_all == 0) | (S_all < 0)]
        tv_s, pv_s = S_all[P_all <= 1], P_all[P_all <= 1]

        def val_fn(P_, run):
            o_, _ = G.score(P_, tv_s, V, run=run)
            return o_[pv_s == 1].mean()

        gru_P, g_info = G.train(
            tr_s, None, V, H=64, E=16, T=192 if len(tr_s) > 256 else 32,
            B=64 if len(tr_s) > 256 else 16, lr=3e-3, budget_s=args.gru_budget, seed=0,
            log=lambda m: print(m, flush=True), val_fn=val_fn, n_val=10,
        )
        out["gru_train_info"] = {"steps": g_info["steps"], "train_seconds": round(g_info["train_seconds"], 1)}

    if gru_P is not None:
        import gru_char as G
        t0 = time.perf_counter()
        probs_stream, _ = G.predict_probs(gru_P, st["S"], V)
        real_pos = st["S"] >= 0
        gru_p = probs_stream[real_pos]
        gru_b = _bits_from_probs(gru_p, tok)
        gru_sec = round(time.perf_counter() - t0, 2)
        out["models"]["gru64"] = {
            "val_bits": round(float(gru_b[va].mean()), 5),
            "test_bits": round(float(gru_b[te].mean()), 5),
            "score_wall_s": gru_sec,
        }
        bits_te["gru64"] = gru_b[te]
        print(f"[seq] gru64              val={gru_b[va].mean():.4f}  test={gru_b[te].mean():.4f} bits/tok ({gru_sec}s)", flush=True)

        gru_p64 = _pad_probs(gru_p, nbits=nbits)
        best_gru_cmx = None
        for lr in (2, 6):
            c_res, meta_res = run_cmx_sequence(tok, per, cust_id, base_p64=gru_p64, nbits=nbits, hbits=args.hbits, lr=lr)
            vb = float(c_res[va].mean())
            if best_gru_cmx is None or vb < best_gru_cmx[0]:
                best_gru_cmx = (vb, lr, c_res, meta_res)
        _, best_lr, c_gru_cmx, meta_gru_cmx = best_gru_cmx
        out["models"]["cmx_base_gru64"] = {
            "val_bits": round(float(c_gru_cmx[va].mean()), 5),
            "test_bits": round(float(c_gru_cmx[te].mean()), 5),
            "selected_lr": best_lr,
            **meta_gru_cmx,
        }
        bits_te["cmx_base_gru64"] = c_gru_cmx[te]
        print(f"[seq] cmx_base(gru,lr={best_lr}) val={c_gru_cmx[va].mean():.4f}  test={c_gru_cmx[te].mean():.4f} bits/tok", flush=True)
    else:
        out["gru64_status"] = (
            "skipped: B_gru64_params.npz not found and --train-gru not set (or jax not installed)"
            if not _has_pkg("jax") or not args.train_gru else "skipped"
        )

    # Customer-clustered paired bootstrap comparisons (positive gain => new model uses fewer bits/token)
    pairs = []
    if "cmx_base_lgb" in bits_te:
        pairs.extend([
            ("cmx_base_lgb vs cmx_plain", "cmx_plain", "cmx_base_lgb"),
            ("cmx_base_lgb vs lgb_next_token", "lgb_next_token", "cmx_base_lgb"),
        ])
    if "cmx_base_gru64" in bits_te:
        pairs.extend([
            ("cmx_base_gru64 vs gru64", "gru64", "cmx_base_gru64"),
            ("cmx_base_gru64 vs cmx_plain", "cmx_plain", "cmx_base_gru64"),
        ])
    for idx, (label, base_k, new_k) in enumerate(pairs):
        gain, ci = boot_bits(bits_te[base_k] - bits_te[new_k], cust_id[te], n=2000, seed=1800 + idx)
        out["tests"][label] = {"gain_bits": gain, "ci95": ci, "improved": bool(ci[0] > 0.0)}
        print(f"[seq] {label:34s}: {gain:+.5f} bits ({ci[0]:+.5f} to {ci[1]:+.5f})", flush=True)
    return out


def _best_threshold(score, y_va):
    from sklearn.metrics import precision_recall_curve
    p, r, t = precision_recall_curve(y_va, score)
    if len(t) == 0:
        return float(np.median(score))
    f = 2.0 * p[:-1] * r[:-1] / np.maximum(p[:-1] + r[:-1], 1e-12)
    return float(t[int(np.nanargmax(f))])


def _metrics_of(pred, y, mask):
    p = pred & mask
    tp = int((p & y).sum())
    fp = int((p & ~y).sum())
    fn = int((~pred & y & mask).sum())
    return {
        "precision": round(tp / max(tp + fp, 1), 4),
        "recall": round(tp / max(tp + fn, 1), 4),
        "f1": round(B.f1(tp, fp, fn), 4),
        "tp": tp, "fp": fp, "fn": fn,
    }


def _tabular_df(d, extra=None):
    import pandas as pd
    X = pd.DataFrame({c: d[c].astype("category").cat.codes for c in ("category", "merchant", "age", "gender")})
    for c in ("amount", "ratio", "n_prev", "new_cat", "new_merch", "gap"):
        X[c] = d[c].values
    if extra is not None:
        X[extra[0]] = extra[1]
    return X


def _boosted_scores(X, y, tr, va, seed=0):
    import lightgbm as lgb
    cat = ["category", "merchant", "age", "gender"]
    dtr = lgb.Dataset(X[tr], y[tr], categorical_feature=cat, free_raw_data=False)
    dva = lgb.Dataset(X[va], y[va], categorical_feature=cat, reference=dtr)
    b = lgb.train(
        dict(objective="binary", learning_rate=0.05, num_leaves=31, min_data_in_leaf=50, feature_fraction=0.8,
             bagging_fraction=0.8, bagging_freq=1, verbose=-1, num_threads=1, seed=seed),
        dtr, num_boost_round=1000, valid_sets=[dva], callbacks=[lgb.early_stopping(50, verbose=False)],
    )
    return b.predict(X, num_iteration=b.best_iteration)


def run_fraud_part(d, st, args):
    """Part 2: Study 17-18 fraud validation of learn_decision_list + cross-fitted cmx_score_base / score_gated."""
    import pandas as pd
    from sklearn.metrics import average_precision_score, roc_auc_score
    from sklearn.tree import DecisionTreeClassifier

    y = d.fraud.values.astype(bool)
    per = d.period.values
    fold = d.fold.values
    cust_id = d["customer"].astype("category").cat.codes.values
    tok, V = st["tok"], st["V"]
    TR, VA, TE = per == 0, per == 1, per == 2

    # 1. Cross-fitted CMX surprise scores (plain + residual LightGBM base, standard + anomaly-safe gated)
    surprises = {}
    s_plain, s_plain_g, thrs_plain = run_cmx_crossfit_surprise(
        tok, per, cust_id, fold, base_p64_by_fold=None, nbits=6, hbits=args.hbits,
    )
    surprises["cmx_plain"] = s_plain
    surprises["cmx_plain_gated"] = s_plain_g

    if _has_pkg("lightgbm"):
        X_nt = causal_next_token_features(d, tok, V)
        bp_by_fold = {}
        for f in (0, 1):
            p_f = fit_predict_lgb_next_token(
                X_nt, tok, V, TR & (fold == f), VA & (fold == f),
                seed=180 + f, num_boost_round=args.lgb_rounds,
            )
            bp_by_fold[f] = _pad_probs(p_f, nbits=6)
        s_base, s_base_g, thrs_base = run_cmx_crossfit_surprise(
            tok, per, cust_id, fold, base_p64_by_fold=bp_by_fold, nbits=6, hbits=args.hbits,
        )
        surprises["cmx_base_lgb"] = s_base
        surprises["cmx_base_lgb_gated"] = s_base_g
    else:
        thrs_base = None

    surp_metrics = {}
    for nm, sc in surprises.items():
        surp_metrics[nm] = {
            "val_ap": round(float(average_precision_score(y[VA], sc[VA])), 4),
            "test_ap": round(float(average_precision_score(y[TE], sc[TE])), 4),
            "test_auc": round(float(roc_auc_score(y[TE], sc[TE])), 4),
        }
        print(f"[fraud] surprise {nm:20s} val_AP={surp_metrics[nm]['val_ap']:.4f} test_AP={surp_metrics[nm]['test_ap']:.4f}", flush=True)
    best_surp_name = max(surp_metrics, key=lambda k: surp_metrics[k]["val_ap"])
    best_surp = surprises[best_surp_name]

    # 2. Readable rule learners: Study 17 learn_rules vs new learn_decision_list (without & with surprise)
    P0, names0 = B.predicates(d)
    t0 = time.perf_counter()
    r17, chk17 = B.learn_rules(P0[:, TR], y[TR], max_rules=3, budget=args.rule_budget)
    val17 = [_metrics_of(B.apply_rules(P0, r17[:k]), y, VA)["f1"] for k in range(1, len(r17) + 1)]
    k17 = int(np.argmax(val17)) + 1
    pred_r17 = B.apply_rules(P0, r17[:k17])
    text_r17 = [" AND ".join(names0[j] for j in conj) for conj in r17[:k17]]
    t_r17 = round(time.perf_counter() - t0, 2)

    t0 = time.perf_counter()
    dl0, chk_dl0 = B.learn_decision_list(
        P0[:, TR], y[TR], max_rules=args.dl_max_rules, budget=args.dl_budget, max_len=3, exc_max_len=2,
    )
    val_dl0 = [_metrics_of(B.apply_decision_list(P0, dl0[:k]), y, VA)["f1"] for k in range(1, len(dl0) + 1)]
    k_dl0 = int(np.argmax(val_dl0)) + 1 if val_dl0 else 0
    pred_dl0 = B.apply_decision_list(P0, dl0[:k_dl0]) if k_dl0 else np.zeros(len(d), dtype=bool)
    text_dl0 = B.format_decision_list(dl0[:k_dl0], names0)
    t_dl0 = round(time.perf_counter() - t0, 2)

    P1, names1 = B.predicates(d, extra=(best_surp_name, best_surp))
    t0 = time.perf_counter()
    dl1, chk_dl1 = B.learn_decision_list(
        P1[:, TR], y[TR], max_rules=args.dl_max_rules, budget=args.dl_budget, max_len=3, exc_max_len=2,
    )
    val_dl1 = [_metrics_of(B.apply_decision_list(P1, dl1[:k]), y, VA)["f1"] for k in range(1, len(dl1) + 1)]
    k_dl1 = int(np.argmax(val_dl1)) + 1 if val_dl1 else 0
    pred_dl1 = B.apply_decision_list(P1, dl1[:k_dl1]) if k_dl1 else np.zeros(len(d), dtype=bool)
    text_dl1 = B.format_decision_list(dl1[:k_dl1], names1)
    t_dl1 = round(time.perf_counter() - t0, 2)

    # 3. Depth-3 decision tree & LightGBM tabular (without & with best CMX surprise)
    X0 = _tabular_df(d)
    Xo = pd.get_dummies(X0, columns=["category", "merchant", "age", "gender"]).astype(float)
    dt3 = DecisionTreeClassifier(max_depth=3, random_state=0).fit(Xo[TR], y[TR])
    sc_dt3 = dt3.predict_proba(Xo)[:, 1]
    thr_dt3 = _best_threshold(sc_dt3[VA], y[VA])
    pred_dt3 = sc_dt3 >= thr_dt3

    # a tree with as many conditions as the decision list: the depth-3 tree (6 splits) is not a match in size for a
    # list of some 30 conditions (docs/check_28761d7.md, section 7)
    n_cond = sum(len(conj) + sum(len(e) for e in excs) for conj, excs in dl0[:k_dl0])
    n_cond17 = sum(len(conj) for conj in r17[:k17])
    dts = DecisionTreeClassifier(max_leaf_nodes=max(2, n_cond + 1), random_state=0).fit(Xo[TR], y[TR])
    sc_dts = dts.predict_proba(Xo)[:, 1]
    pred_dts = sc_dts >= _best_threshold(sc_dts[VA], y[VA])

    preds = {
        "rules_study17": pred_r17,
        "decision_list": pred_dl0,
        "decision_list_plus_cmx": pred_dl1,
        "tree_depth3": pred_dt3,
        "tree_same_size": pred_dts,
    }
    gb_info = {}
    if _has_pkg("lightgbm"):
        sc_gb0 = _boosted_scores(X0, y, TR, VA, seed=0)
        thr_gb0 = _best_threshold(sc_gb0[VA], y[VA])
        preds["lightgbm_base"] = sc_gb0 >= thr_gb0

        X1 = _tabular_df(d, extra=("cmx_surprise", best_surp))
        sc_gb1 = _boosted_scores(X1, y, TR, VA, seed=0)
        thr_gb1 = _best_threshold(sc_gb1[VA], y[VA])
        preds["lightgbm_plus_cmx"] = sc_gb1 >= thr_gb1

        gb_info = {
            "lightgbm_base_ap": round(float(average_precision_score(y[TE], sc_gb0[TE])), 4),
            "lightgbm_base_auc": round(float(roc_auc_score(y[TE], sc_gb0[TE])), 4),
            "lightgbm_plus_cmx_ap": round(float(average_precision_score(y[TE], sc_gb1[TE])), 4),
            "lightgbm_plus_cmx_auc": round(float(roc_auc_score(y[TE], sc_gb1[TE])), 4),
            "ap_diff_boot": boot_ap_diff(sc_gb1[TE], sc_gb0[TE], y[TE], cust_id[TE], n=500, seed=171),
        }

    metrics = {}
    for k, pr in preds.items():
        m_te = _metrics_of(pr, y, TE)
        m_va = _metrics_of(pr, y, VA)
        metrics[k] = {**m_te, "val_f1": m_va["f1"]}
        print(f"[fraud] {k:24s} val_F1={m_va['f1']:.4f}  test_P={m_te['precision']:.4f} R={m_te['recall']:.4f} F1={m_te['f1']:.4f}", flush=True)

    preds_te = {k: pr[TE] for k, pr in preds.items()}
    comparisons = [
        ("decision_list vs rules_study17", "decision_list", "rules_study17"),
        ("decision_list vs tree_depth3", "decision_list", "tree_depth3"),
        ("decision_list vs tree_same_size", "decision_list", "tree_same_size"),
        ("decision_list_plus_cmx vs decision_list", "decision_list_plus_cmx", "decision_list"),
        ("decision_list_plus_cmx vs tree_depth3", "decision_list_plus_cmx", "tree_depth3"),
    ]
    if "lightgbm_plus_cmx" in preds:
        comparisons.append(("lightgbm_plus_cmx vs lightgbm_base", "lightgbm_plus_cmx", "lightgbm_base"))
    tests = {}
    for idx, (label, a, b) in enumerate(comparisons):
        diff, ci = boot_f1_diff(preds_te, y[TE], cust_id[TE], a, b, n=2000, seed=1700 + idx)
        tests[label] = {"diff_f1": diff, "ci95": ci, "improved": bool(ci[0] > 0.0)}
        print(f"[fraud] {label:40s}: {diff:+.4f} F1 ({ci[0]:+.4f} to {ci[1]:+.4f})", flush=True)

    return {
        "frauds": {"train": int(y[TR].sum()), "validation": int(y[VA].sum()), "test": int(y[TE].sum())},
        "best_surprise_by_val_ap": best_surp_name,
        "surprise_scores": surp_metrics,
        "gate_thresholds": {"plain": thrs_plain, "base_lgb": thrs_base},
        "metrics": metrics,
        "lightgbm_ranking": gb_info,
        "tests_f1": tests,
        "rules_study17": {"size": k17, "conditions": n_cond17, "checked": chk17, "seconds": t_r17, "text": text_r17},
        "decision_list": {"size": k_dl0, "conditions": n_cond, "checked": chk_dl0, "seconds": t_dl0, "text": text_dl0},
        "tree_same_size": {"splits": int(dts.get_n_leaves() - 1)},
        "tree_depth3": {"splits": int(dt3.get_n_leaves() - 1)},
        "decision_list_plus_cmx": {"size": k_dl1, "checked": chk_dl1, "seconds": t_dl1, "text": text_dl1},
    }


def main():
    p = argparse.ArgumentParser(description="BankSim Studies 17-18 validation: cmx_score_base + learn_decision_list")
    p.add_argument("--check-only", action="store_true", help="Inspect BankSim CSV, cache18, and packages and exit")
    p.add_argument("--part", default="all", choices=["seq", "fraud", "all"])
    p.add_argument("--csv", default=None, help="Path to BankSim bs140513_032310.csv (overrides BANKSIM_CSV)")
    p.add_argument("--cache18", default=CACHE18, help="Path to Study 18 cache (optional B_gru64_params.npz)")
    p.add_argument("--train-gru", action="store_true", help="Train Study 18 GRU-64 if B_gru64_params.npz is missing")
    p.add_argument("--gru-budget", type=float, default=600.0, help="CPU seconds for GRU training if --train-gru")
    p.add_argument("--lgb-rounds", type=int, default=300)
    p.add_argument("--hbits", type=int, default=20, help="CMX shared hash-table bits (20 on real BankSim, 14 in smoke)")
    p.add_argument("--rule-budget", type=int, default=5000)
    p.add_argument("--dl-budget", type=int, default=4000)
    p.add_argument("--dl-max-rules", type=int, default=5)
    p.add_argument("--synthetic-smoke", action="store_true", help="Run end-to-end smoke check on synthetic payment data")
    p.add_argument("--out", default=None, help="Output JSON path (default: results/validate_banksim.json)")
    args = p.parse_args()

    if args.check_only:
        info = preflight(csv_path=args.csv, cache18=args.cache18)
        print(json.dumps(info, indent=1))
        sys.exit(0 if info["banksim_csv_exists"] else 2)

    if args.csv:
        B.CSV = args.csv

    if args.synthetic_smoke:
        args.hbits = min(args.hbits, 14)
        args.lgb_rounds = min(args.lgb_rounds, 60)
        args.rule_budget = min(args.rule_budget, 800)
        args.dl_budget = min(args.dl_budget, 800)
        d = make_synthetic_banksim()
        dataset_tag = "synthetic_smoke"
    else:
        if not os.path.isfile(B.CSV):
            raise FileNotFoundError(
                f"BankSim CSV not found at {B.CSV!r}. Download Kaggle 'banksim1' (bs140513_032310.csv) "
                "and set BANKSIM_CSV or pass --csv PATH."
            )
        d = B.load()
        dataset_tag = "banksim_real"

    st = build_stream_from_df(d)
    result = {"dataset": dataset_tag, "n_payments": int(len(d)), "n_customers": int(d["customer"].nunique())}
    if args.part in ("seq", "all"):
        result["seq"] = run_seq_part(d, st, args)
    if args.part in ("fraud", "all"):
        result["fraud"] = run_fraud_part(d, st, args)

    out_path = args.out or os.path.join(
        RES, "validate_banksim_smoke.json" if args.synthetic_smoke else "validate_banksim.json"
    )
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w") as f:
        json.dump(result, f, indent=1)
    print(f"\nSaved: {out_path}")


if __name__ == "__main__":
    main()
