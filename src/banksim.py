"""Study 17: one real dataset. BankSim (Lopez-Rojas and Axelsson 2014), synthetic card payments built from
real bank data: 594,643 payments by 4,112 customers at 50 merchants, 7,200 frauds. CC BY-NC-SA 4.0: the
data is not in this repository; set BANKSIM_CSV to the file bs140513_032310.csv (Kaggle "banksim1").

Split by time: steps 0-119 training, 120-139 validation (every choice), 140-179 test.
Every feature of a payment uses only its customer's earlier payments.
"""
import os

import numpy as np
import pandas as pd

CSV = os.environ.get("BANKSIM_CSV", "/home/claude/data/banksim/bs140513_032310.csv")
TRAIN_END, VAL_END = 120, 140


def load():
    d = pd.read_csv(CSV, quotechar="'")
    for c in ["customer", "age", "gender", "zipcodeOri", "merchant", "zipMerchant", "category"]:
        d[c] = d[c].astype(str).str.strip("'")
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
    d["period"] = np.where(d["step"] < TRAIN_END, 0, np.where(d["step"] < VAL_END, 1, 2))
    d["fold"] = d["customer"].map(lambda c: int(c[1:]) % 2)        # customer folds for cross-fitted scores
    return d


# ------------------------------------------------------------------------------------------------ rules
def predicates(d, extra=None):
    """Candidate conditions and their names. Thresholds come from the training period only."""
    tr = d[d.period == 0]
    P, names = [], []

    def add(mask, name):
        P.append(np.asarray(mask, dtype=bool))
        names.append(name)
    for c in sorted(d.category.unique()):
        add(d.category == c, f"category = {c}")
    for m in sorted(d.merchant.unique()):
        add(d.merchant == m, f"merchant = {m}")
    for a in sorted(d.age.unique()):
        add(d.age == a, f"age group = {a}")
    for s in sorted(d.gender.unique()):
        add(d.gender == s, f"gender = {s}")
    for q in (0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.925, 0.95, 0.975, 0.99):
        t = round(float(tr.amount.quantile(q)), 2)
        add(d.amount >= t, f"amount >= {t}")
    for q in (0.1, 0.25, 0.5):
        t = round(float(tr.amount.quantile(q)), 2)
        add(d.amount < t, f"amount < {t}")
    for t in (1.5, 2, 3, 5, 10):
        add(d.ratio >= t, f"amount >= {t} x the customer's average")
    add(d.new_cat == 1, "first payment in this category")
    add(d.new_merch == 1, "first payment at this merchant")
    for t in (5, 10, 20):
        add(d.n_prev < t, f"fewer than {t} earlier payments")
    if extra is not None:                                          # study 17 part C: sequence surprise
        name, col = extra
        for q in (0.9, 0.95, 0.98, 0.99, 0.995):
            t = round(float(np.quantile(col[d.period.values == 0], q)), 3)
            add(col >= t, f"{name} >= {t}")
    return np.array(P), names


def f1(tp, fp, fn):
    return 2 * tp / max(2 * tp + fp + fn, 1)


def search_rule(P, y, covered, guide_order, budget=5000, max_len=3, beam_keep=60):
    """Best-first search over conjunctions of up to max_len conditions; every candidate is checked exactly on
    the data. Score of a candidate c: F1 of (rule set so far OR c). The guide orders extensions by mutual
    information with the label. Returns (best conjunction, its F1, candidates checked)."""
    import heapq
    pos = y.sum()

    def score(mask):
        m = covered | mask
        tp = int((m & y).sum())
        return f1(tp, int(m.sum()) - tp, int(pos) - tp)
    heap, n, best = [], 0, ((), -1.0)
    for j in guide_order:
        s = score(P[j])
        n += 1
        heapq.heappush(heap, (-s, (j,), j))
        if s > best[1]:
            best = ((j,), s)
    expanded = set()
    while heap and n < budget:
        negs, conj, _ = heapq.heappop(heap)
        if len(conj) >= max_len or conj in expanded:
            continue
        expanded.add(conj)
        base = np.logical_and.reduce([P[j] for j in conj])
        if not (base & y).any():
            continue
        kids = []
        for j in guide_order[:beam_keep]:
            if j in conj:
                continue
            c = tuple(sorted(conj + (j,)))
            if c in expanded:
                continue
            m = base & P[j]
            s = score(m)
            n += 1
            kids.append((s, c))
            if s > best[1]:
                best = (c, s)
            if n >= budget:
                break
        for s, c in kids:
            heapq.heappush(heap, (-s, c, c[-1]))
    return best[0], best[1], n


def mutual_info(P, y):
    n, py = len(y), y.mean()
    out = np.zeros(len(P))
    for i, m in enumerate(P):
        pm = m.mean()
        for a, pa in ((m, pm), (~m, 1 - pm)):
            for b, pb in ((y, py), (~y, 1 - py)):
                pab = (a & b).mean()
                if pab > 0:
                    out[i] += pab * np.log(pab / (pa * pb))
    return out


def learn_rules(P, y, max_rules=3, budget=5000):
    """Sequential covering: add the rule that most raises the rule set's F1, up to max_rules."""
    rules, covered, checked = [], np.zeros(len(y), dtype=bool), 0
    for _ in range(max_rules):
        order = list(np.argsort(-mutual_info(P[:, ~covered], y[~covered])))
        conj, s, n = search_rule(P, y, covered, order, budget)
        checked += n
        rules.append(conj)
        covered = covered | np.logical_and.reduce([P[j] for j in conj])
    return rules, checked


def apply_rules(P, rules):
    out = np.zeros(P.shape[1], dtype=bool)
    for conj in rules:
        out |= np.logical_and.reduce([P[j] for j in conj])
    return out


# ------------------------------------------------------------------------------------------- sequences
def tokens(d):
    """Token per payment: category x amount quartile of the training period (60 symbols)."""
    cats = sorted(d.category.unique())
    ci = d.category.map({c: i for i, c in enumerate(cats)}).values
    qs = np.quantile(d[d.period == 0].amount, [0.25, 0.5, 0.75])
    ai = np.searchsorted(qs, d.amount.values, side="right")
    return ci * 4 + ai, len(cats) * 4
