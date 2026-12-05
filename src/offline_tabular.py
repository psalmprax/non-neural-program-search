"""A generated "dirty" payment table: string extractors synthesized once from three examples (sx.c), the context
mixer's per-customer surprise (cmx.c, cross-fitted over two halves of the customers), LightGBM on top.

Arms (test period, LightGBM with the same settings):
  1. `tfidf_only_lightgbm`: TF-IDF on raw_memo + step/lengths (no extraction from the dirty strings).
  2. `std_pandas_regex_tfidf_lightgbm`: regular expressions for amount and date, TF-IDF on raw_memo. Row by row:
     no feature of the customer's earlier payments.
  3. `std_plus_customer_history_lightgbm`: arm 2 plus three pandas features of the customer's earlier payments
     (payments so far in this category, their share, amount over the customer's average so far).
  4. `offline_synth_only_lightgbm`: the sx.c extractors in place of the regular expressions.
  5. `offline_synth_plus_cmx_lightgbm`: arm 4 plus the mixer's surprise of each payment in its customer's sequence.

The label of the generated table depends most on whether the category is new for the customer, so the comparison
that says something about the mixer is 5 against 3, not 5 against 2. Commit 28761d7 reported 5 against 2
(+0.18 AP on seed 7); against 3 the mixer arm is behind on each of five seeds (docs/check_28761d7.md, section 6).
What the table does show: three examples a column are enough for sx.c to synthesize extractors that are right on
every row (test_hybrid_all.py), with no model call when the pipeline runs.
"""
import datetime as dt
import json
import os
import random
import sys
import time

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import average_precision_score, f1_score

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import cmx_cascade as CC  # noqa: E402
from nnps.strings import synthesize_strings  # noqa: E402


def make_dirty_enterprise_table(n_customers=220, rows_per_cust=36, seed=7):
    """Synthetic dirty enterprise transaction table where fraud hides in messy string columns AND per-customer
    behavioral novelty (which stateless row-wise regex+TF-IDF+LightGBM cannot see without per-entity state):
      - `raw_amount`: messy currency strings ("USD $1,240.50", "USD $18.25")
      - `raw_date`: messy EU dates ("25/04/2024")
      - `raw_memo`: messy merchant tags ("POS:TRAVEL-AIRLINE#8812", "POS:GROCERY-LOCAL#104")
    """
    rng = random.Random(seed)
    cats = ["GROCERY", "COFFEE", "UTILITY", "TRAVEL", "LUXURY", "CRYPTO"]
    subcats = {"GROCERY": "LOCAL", "COFFEE": "CAFE", "UTILITY": "BILL",
               "TRAVEL": "AIRLINE", "LUXURY": "WATCH", "CRYPTO": "EXCH"}
    rows = []
    for cid in range(n_customers):
        # Each customer has 2 idiosyncratic normal categories (can be ANY of the 6, so global category alone
        # cannot tell whether a customer's purchase is normal vs out-of-habit!) and a normal spending level.
        home_cats = rng.sample(cats, 2)
        off_cats = [c for c in cats if c not in home_cats]
        base_amt = rng.uniform(25.0, 140.0)
        for step in range(rows_per_cust):
            period = 0 if step < 20 else (1 if step < 27 else 2)
            is_novel_cat = rng.random() < 0.14
            cat = rng.choice(off_cats) if is_novel_cat else home_cats[step % 2]
            is_amt_spike = (is_novel_cat and rng.random() < 0.70) or ((not is_novel_cat) and rng.random() < 0.06)
            amt = rng.uniform(500.0, 2600.0) if is_amt_spike else max(3.0, rng.gauss(base_amt, 15.0))
            d = dt.datetime(2024, rng.randint(1, 12), rng.randint(1, 28))
            is_late_day = d.day >= 22
            # Fraud driven by BOTH messy fields (high amount, risky cat, late day) AND customer novelty!
            logit = -5.2
            if amt >= 500.0:
                logit += 2.2
            if cat in ("TRAVEL", "LUXURY", "CRYPTO"):
                logit += 1.4
            if is_late_day:
                logit += 1.2
            if is_novel_cat:
                logit += 3.2
            if is_novel_cat and amt >= 500.0:
                logit += 0.6
            prob = 1.0 / (1.0 + np.exp(-logit))
            y = int(rng.random() < prob)

            raw_amt = f"USD ${amt:,.2f}"
            raw_date = d.strftime("%d/%m/%Y")
            raw_memo = f"POS:{cat}-{subcats[cat]}#{rng.randint(100, 9999)}"
            rows.append({
                "customer": cid,
                "fold": cid % 2,
                "step": step,
                "period": period,
                "raw_amt": raw_amt,
                "raw_date": raw_date,
                "raw_memo": raw_memo,
                "len_memo": len(raw_memo),
                "len_amt": len(raw_amt),
                "y": y,
            })
    return rows


def synthesize_column_extractors(rows):
    """Offline step (runs ONCE at pipeline build time): synthesize deterministic sx.c programs for dirty columns."""
    t0 = time.perf_counter()
    memo_ex = [
        (["POS:GROCERY-LOCAL#104"], "GROCERY"),
        (["POS:TRAVEL-AIRLINE#8812"], "TRAVEL"),
        (["POS:CRYPTO-EXCH#551"], "CRYPTO"),
    ]
    memo_unl = [[r["raw_memo"]] for r in rows[:40]]
    memo_seed = ("Substitute", [("in", 0), ("lit", "POS:"), ("lit", "")])
    r_memo = synthesize_strings(memo_ex, time_limit=3.0, seeds=[(memo_seed, 1)], unlabeled=memo_unl,
                                split=True, patience=2, use_views=False, top_k=1)

    amt_ex = [
        (["USD $1,240.50"], "1240.50"),
        (["USD $18.25"], "18.25"),
        (["USD $650.00"], "650.00"),
    ]
    amt_unl = [[r["raw_amt"]] for r in rows[:40]]
    r_amt = synthesize_strings(amt_ex, time_limit=3.0, unlabeled=amt_unl, split=True, patience=2, use_views=False, top_k=1)

    date_ex = [
        (["05/04/2024"], "5"),
        (["08/11/2024"], "8"),
        (["03/07/2024"], "3"),
    ]
    date_unl = [[r["raw_date"]] for r in rows[:40]]
    r_day = synthesize_strings(date_ex, time_limit=3.0, unlabeled=date_unl, split=True, patience=2,
                               use_views=True, full_column_views=True, top_k=1)

    synth_sec = time.perf_counter() - t0
    return {
        "memo": r_memo,
        "amt": r_amt,
        "day": r_day,
        "offline_synth_sec": round(synth_sec, 3),
    }


def crossfit_cmx_surprise(rows, toks, periods, nbits=6, hbits=14, lbits=6):
    """2-fold customer cross-fitted cmx.c surprise scores (zero in-sample period-0 scoring!):
      - Fold-0 customers are scored by a CMX shared model trained ONLY on fold-1 period-0 customers.
      - Fold-1 customers are scored by a CMX shared model trained ONLY on fold-0 period-0 customers.
      - Every customer's chronological sequence (period 0 -> 1 -> 2) is scored strictly causally with
        frozen shared model (mode=4) from a fresh entity state so train/val/test have identical covariate
        distributions and zero customer-memorization leakage.
    """
    by_cust = {}
    for idx, r in enumerate(rows):
        by_cust.setdefault(r["customer"], []).append(idx)

    fold_models = {}
    for eval_fold in (0, 1):
        train_fold = 1 - eval_fold
        cas = CC.StreamingAnomalyCascade(nbits=nbits, hbits=hbits, lbits=lbits, alert_frac=0.05)
        tr_streams = {
            c: ([int(toks[i]) for i in idxs if periods[i] == 0], None)
            for c, idxs in by_cust.items()
            if (c % 2) == train_fold
        }
        cas.fit(tr_streams, use_aux=False)
        fold_models[eval_fold] = cas

    surprise = np.zeros(len(rows), dtype=np.float32)
    for c, idxs in by_cust.items():
        cas = fold_models[c % 2]
        e = cas.model.entity()
        b_all, _ = cas.model.score(e, toks[idxs], aux=None, mode=4)
        surprise[idxs] = b_all.astype(np.float32)
    return surprise, fold_models


def build_standard_baseline_features(rows, tr_mask):
    """Strong standard data-science baseline: pandas regex amount + datetime parsing + word TF-IDF on raw_memo
    (TF-IDF vocabulary/IDF fitted strictly on period 0 training rows)."""
    df = pd.DataFrame(rows)
    step = df["step"].to_numpy(dtype=np.float32)
    len_memo = df["len_memo"].to_numpy(dtype=np.float32)
    len_amt = df["len_amt"].to_numpy(dtype=np.float32)

    # Standard pandas/regex parsing of dirty currency and EU date columns
    amt_regex = df["raw_amt"].str.replace(r"[^0-9.\-]", "", regex=True).astype(np.float32).to_numpy()
    dt_parsed = pd.to_datetime(df["raw_date"], format="%d/%m/%Y")
    day_regex = dt_parsed.dt.day.to_numpy(dtype=np.float32)
    month_regex = dt_parsed.dt.month.to_numpy(dtype=np.float32)

    # Word-level TF-IDF strips random numeric '#8812' suffixes cleanly and captures POS/cat/subcat tokens
    vec = TfidfVectorizer(analyzer="word", token_pattern=r"[A-Za-z]+", ngram_range=(1, 2), max_features=64)
    vec.fit(df.loc[tr_mask, "raw_memo"])
    tfidf = vec.transform(df["raw_memo"]).toarray().astype(np.float32)

    X_tfidf_only = np.column_stack([step, len_memo, len_amt, tfidf]).astype(np.float32)
    X_std_regex_tfidf = np.column_stack([step, len_memo, len_amt, amt_regex, day_regex, month_regex, tfidf]).astype(np.float32)
    return X_tfidf_only, X_std_regex_tfidf


def customer_history_features(rows):
    """Three features of a customer's earlier payments, each from rows before the payment only (rows are in
    customer, step order): payments so far in this category, their share, amount over the average so far."""
    df = pd.DataFrame(rows)
    cat = df["raw_memo"].str.extract(r"POS:([A-Z]+)-")[0]
    amt = df["raw_amt"].str.replace(r"[^0-9.\-]", "", regex=True).astype(float)
    n_prev = df.groupby("customer", sort=False).cumcount()
    cat_prev = df.assign(cat=cat).groupby(["customer", "cat"], sort=False).cumcount()
    mean_prev = (amt.groupby(df["customer"], sort=False).cumsum() - amt) / n_prev.clip(lower=1)
    ratio = np.where(n_prev > 0, amt / mean_prev.clip(lower=1e-9), 1.0)
    return np.column_stack([cat_prev, cat_prev / n_prev.clip(lower=1), ratio]).astype(np.float32)


def benchmark_offline_tabular(seed=7):
    rows = make_dirty_enterprise_table(n_customers=220, rows_per_cust=36, seed=seed)
    ext = synthesize_column_extractors(rows)
    assert ext["memo"] and ext["amt"] and ext["day"], "sx.c failed to synthesize dirty column extractors"

    periods = np.array([r["period"] for r in rows])
    y = np.array([r["y"] for r in rows])
    tr, va, te = periods == 0, periods == 1, periods == 2

    # Strong standard baselines (no strawman hash!)
    X_tfidf_only, X_std_regex_tfidf = build_standard_baseline_features(rows, tr)

    # Enriched features: compiled deterministic sx.c extractors + 2-fold customer cross-fitted cmx.c surprise
    t_ext = time.perf_counter()
    cats_str = [ext["memo"]["run"]([r["raw_memo"]]) or "" for r in rows]
    amts_val = np.array([float((ext["amt"]["run"]([r["raw_amt"]]) or "0").replace(",", "")) for r in rows], dtype=np.float32)
    days_val = np.array([int(ext["day"]["run"]([r["raw_date"]]) or "0") for r in rows], dtype=np.float32)
    tr_cats = sorted({cats_str[i] for i in range(len(rows)) if tr[i]})
    vocab = {c: i for i, c in enumerate(tr_cats)}
    unk_id = len(vocab)
    cat_ids = np.array([vocab.get(c, unk_id) for c in cats_str], dtype=np.int32)
    qs = np.quantile(amts_val[tr], [0.25, 0.5, 0.75])
    toks = np.clip(cat_ids * 4 + np.searchsorted(qs, amts_val, side="right"), 0, (1 << 6) - 1).astype(np.int32)
    cat_toks = np.clip(cat_ids, 0, (1 << 3) - 1).astype(np.int32)
    surprise, _ = crossfit_cmx_surprise(rows, toks, periods, nbits=6, hbits=14, lbits=6)
    surprise_cat, _ = crossfit_cmx_surprise(rows, cat_toks, periods, nbits=3, hbits=12, lbits=6)
    extract_ms_per_row = 1000.0 * (time.perf_counter() - t_ext) / len(rows)

    step = np.array([r["step"] for r in rows], dtype=np.float32)
    len_memo = np.array([r["len_memo"] for r in rows], dtype=np.float32)
    len_amt = np.array([r["len_amt"] for r in rows], dtype=np.float32)

    X_synth_only = np.column_stack([step, len_memo, len_amt, cat_ids, amts_val, days_val]).astype(np.float32)
    X_synth_cmx = np.column_stack([X_synth_only, surprise, surprise_cat]).astype(np.float32)

    def fit_eval(X):
        X = np.asarray(X, dtype=np.float32)
        clf = lgb.LGBMClassifier(n_estimators=120, num_leaves=15, learning_rate=0.05, random_state=0, verbose=-1)
        clf.fit(X[tr], y[tr])
        p_va = clf.predict_proba(X[va])[:, 1]
        best_thr, best_f1 = 0.5, -1.0
        for thr in np.linspace(0.05, 0.95, 37):
            s = f1_score(y[va], p_va >= thr, zero_division=0)
            if s > best_f1:
                best_f1, best_thr = s, float(thr)
        t_inf = time.perf_counter()
        p_te = clf.predict_proba(X[te])[:, 1]
        inf_ms_per_row = 1000.0 * (time.perf_counter() - t_inf) / int(te.sum())
        return {
            "test_f1": round(float(f1_score(y[te], p_te >= best_thr, zero_division=0)), 4),
            "test_ap": round(float(average_precision_score(y[te], p_te)), 4),
            "lgb_inf_ms_per_row": round(inf_ms_per_row, 5),
        }

    tfidf_res = fit_eval(X_tfidf_only)
    std_res = fit_eval(X_std_regex_tfidf)
    hist_res = fit_eval(np.column_stack([X_std_regex_tfidf, customer_history_features(rows)]))
    synth_only_res = fit_eval(X_synth_only)
    synth_cmx_res = fit_eval(X_synth_cmx)
    return {
        "seed": seed,
        "n_rows": len(rows),
        "n_test": int(te.sum()),
        "test_fraud_rate": round(float(y[te].mean()), 4),
        "cmx_crossfit": "2-fold customer cross-fitting (zero in-sample period-0 scoring)",
        "offline_synth_sec": ext["offline_synth_sec"],
        "extractors": {
            "memo": ext["memo"]["text"],
            "amt": ext["amt"]["text"],
            "day": ext["day"]["text"],
        },
        "runtime_llm_ms_per_row": 0.0,
        "extract_plus_cmx_ms_per_row": round(extract_ms_per_row, 4),
        "tfidf_only_lightgbm": tfidf_res,
        "std_pandas_regex_tfidf_lightgbm": std_res,
        "std_plus_customer_history_lightgbm": hist_res,
        "offline_synth_only_lightgbm": synth_only_res,
        "offline_synth_plus_cmx_lightgbm": synth_cmx_res,
        "delta_f1_vs_std_regex_tfidf": round(synth_cmx_res["test_f1"] - std_res["test_f1"], 4),
        "delta_ap_vs_std_regex_tfidf": round(synth_cmx_res["test_ap"] - std_res["test_ap"], 4),
        "delta_f1_vs_std_plus_history": round(synth_cmx_res["test_f1"] - hist_res["test_f1"], 4),
        "delta_ap_vs_std_plus_history": round(synth_cmx_res["test_ap"] - hist_res["test_ap"], 4),
    }


SPEED_KEYS = ("offline_synth_sec", "extract_plus_cmx_ms_per_row", "lgb_inf_ms_per_row")


if __name__ == "__main__":
    seeds = (7, 8, 9, 10, 11)                             # 7 is the seed of commit 28761d7
    runs = [benchmark_offline_tabular(seed=sd) for sd in seeds]
    arms = [k for k in runs[0] if k.endswith("_lightgbm")]
    res = {
        "seeds": list(seeds),
        "mean_test_ap": {a: round(float(np.mean([r[a]["test_ap"] for r in runs])), 4) for a in arms},
        "mean_test_f1": {a: round(float(np.mean([r[a]["test_f1"] for r in runs])), 4) for a in arms},
        "seeds_where_the_mixer_arm_beats_baseline_plus_history_ap": sum(r["delta_ap_vs_std_plus_history"] > 0 for r in runs),
        "per_seed": runs,
    }
    out_path = os.path.join(HERE, "..", "results", "offline_tabular_bench.json")
    json.dump(res, open(out_path, "w"), indent=1)
    print(json.dumps({k: v for k, v in res.items() if k != "per_seed"}, indent=1))
