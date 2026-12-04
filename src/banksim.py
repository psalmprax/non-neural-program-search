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
        _, conj, _ = heapq.heappop(heap)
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
    n = len(y)
    out = np.zeros(len(P))
    if n == 0:
        return out
    py = float(y.mean())
    if py <= 0.0 or py >= 1.0:
        return out
    for i, m in enumerate(P):
        pm = float(m.mean())
        if pm <= 0.0 or pm >= 1.0:
            continue
        for a, pa in ((m, pm), (~m, 1.0 - pm)):
            for b, pb in ((y, py), (~y, 1.0 - py)):
                pab = float((a & b).mean())
                if pab > 0.0:
                    out[i] += pab * np.log(pab / (pa * pb))
    return out


def learn_rules(P, y, max_rules=3, budget=5000):
    """Sequential covering: add the rule that most raises the rule set's F1, up to max_rules."""
    rules, covered, checked = [], np.zeros(len(y), dtype=bool), 0
    for _ in range(max_rules):
        order = list(np.argsort(-mutual_info(P[:, ~covered], y[~covered])))
        conj, _, n = search_rule(P, y, covered, order, budget)
        checked += n
        rules.append(conj)
        covered = covered | np.logical_and.reduce([P[j] for j in conj])
    return rules, checked


def apply_rules(P, rules):
    out = np.zeros(P.shape[1], dtype=bool)
    for conj in rules:
        out |= np.logical_and.reduce([P[j] for j in conj])
    return out


def _conj_mask(P, conj):
    if not conj:
        return np.ones(P.shape[1], dtype=bool)
    return np.logical_and.reduce([P[j] for j in conj])


def fbeta(tp, fp, fn, beta=1.0):
    if tp <= 0:
        return 0.0
    b2 = float(beta) * float(beta)
    return (1.0 + b2) * tp / max((1.0 + b2) * tp + fp + b2 * fn, 1e-12)


def benign_enrichment(P, y, mask=None):
    """Directed benign-enrichment score for each predicate on `mask` (positive when P(~y | P_j, mask) > P(~y | mask),
    negative when predicate is fraud-enriched). Unlike symmetric mutual_info, fraud-enriched predicates cannot
    crowd out true benign exception predicates."""
    if mask is None:
        P_sub = P
        sub_y = np.asarray(y, dtype=bool)
    else:
        P_sub = P[:, mask]
        sub_y = np.asarray(y[mask], dtype=bool)
    n = len(sub_y)
    out = np.zeros(len(P), dtype=float)
    if n == 0:
        return out
    fp_tot = int((~sub_y).sum())
    tp_tot = n - fp_tot
    if fp_tot == 0 or tp_tot == 0:
        return out
    r_fp = fp_tot / n
    r_tp = tp_tot / n
    not_y = ~sub_y
    for i, m in enumerate(P_sub):
        n_j = int(m.sum())
        if n_j == 0 or n_j == n:
            continue
        fp_j = int((m & not_y).sum())
        tp_j = n_j - fp_j
        p_fp = fp_j / n_j
        if p_fp > r_fp:
            out[i] = (fp_j / n) * np.log(p_fp / r_fp)
        else:
            p_tp = tp_j / n_j
            out[i] = -(tp_j / n) * np.log(max(p_tp, 1e-12) / r_tp)
    return out


def _search_rule_candidates(P, y, covered, guide_order, budget=2000, max_len=3, beam_keep=60, beta=1.0, top_m=4):
    """Best-first search over positive conjunctions maximizing F_beta of (covered | c); returns up to top_m
    distinct conjunctions ordered by F_beta so downstream exception carving can consider high-recall rules."""
    import heapq
    pos = int(y.sum())

    def score(mask):
        m = covered | mask
        tp = int((m & y).sum())
        return fbeta(tp, int(m.sum()) - tp, pos - tp, beta=beta)

    heap, n = [], 0
    seen_best = {}
    for j in guide_order:
        s = score(P[j])
        n += 1
        c = (j,)
        heapq.heappush(heap, (-s, c, j))
        seen_best[c] = s
    expanded = set()
    while heap and n < budget:
        _, conj, _ = heapq.heappop(heap)
        if len(conj) >= max_len or conj in expanded:
            continue
        expanded.add(conj)
        base = _conj_mask(P, conj)
        if not (base & y).any():
            continue
        kids = []
        for j in guide_order[:beam_keep]:
            if j in conj:
                continue
            c = tuple(sorted(conj + (j,)))
            if c in expanded or c in seen_best:
                continue
            s = score(base & P[j])
            n += 1
            seen_best[c] = s
            kids.append((s, c))
            if n >= budget:
                break
        for s, c in kids:
            heapq.heappush(heap, (-s, c, c[-1]))
    ranked = sorted(seen_best.items(), key=lambda kv: (-kv[1], len(kv[0]), kv[0]))
    return [c for c, s in ranked[:top_m] if s > 0.0], n


def _search_exception(P, y, current_pred, base_mask, guide_order, budget=3000, max_len=2, beam_keep=40):
    """Find a conjunction `exc` of up to max_len conditions maximizing F1 of `(current_pred | (base_mask & ~exc))`
    (or subtracting `exc` from `current_pred` when base_mask is None), conditioned on false positives."""
    import heapq
    pos = int(y.sum())

    def score_exc(exc_mask):
        m = (current_pred & ~exc_mask) if base_mask is None else (current_pred | (base_mask & ~exc_mask))
        tp = int((m & y).sum())
        return f1(tp, int(m.sum()) - tp, pos - tp)

    base_s = score_exc(np.zeros(P.shape[1], dtype=bool))
    best = ((), base_s)
    heap, n, expanded, seen = [], 0, set(), set()
    for j in guide_order[:beam_keep]:
        c = (j,)
        seen.add(c)
        s = score_exc(P[j])
        n += 1
        heapq.heappush(heap, (-s, c, j))
        if s > best[1] + 1e-12:
            best = (c, s)
    while heap and n < budget:
        _, conj, _ = heapq.heappop(heap)
        if len(conj) >= max_len or conj in expanded:
            continue
        expanded.add(conj)
        bm = _conj_mask(P, conj)
        for j in guide_order[:beam_keep]:
            if j in conj:
                continue
            c = tuple(sorted(conj + (j,)))
            if c in expanded or c in seen:
                continue
            seen.add(c)
            s = score_exc(bm & P[j])
            n += 1
            if s > best[1] + 1e-12:
                best = (c, s)
            if len(c) < max_len:
                heapq.heappush(heap, (-s, c, c[-1]))
            if n >= budget:
                break
    return best[0], best[1], n


def _carve_local_exceptions(P, y, pred, base, budget, exc_max_len):
    """Iteratively carve up to 2 local `AND NOT` exceptions from `base` using directed benign-enrichment ranking."""
    pos = int(y.sum())
    excs = []
    eff = base.copy()
    m0 = pred | eff
    tp0 = int((m0 & y).sum())
    best_s = f1(tp0, int(m0.sum()) - tp0, pos - tp0)
    checked = 0
    for _ in range(2):
        fp_count = int((eff & ~y).sum())
        if fp_count == 0:
            break
        exc_order = list(np.argsort(-benign_enrichment(P, y, eff)))
        exc, s_exc, n2 = _search_exception(P, y, pred, eff, exc_order, budget=budget, max_len=exc_max_len)
        checked += n2
        if exc and s_exc > best_s + 1e-6:
            excs.append(exc)
            eff = eff & ~_conj_mask(P, exc)
            best_s = s_exc
        else:
            break
    return excs, eff, best_s, checked


def _carve_global_exceptions(P, y, pred, rules, cur_f1, budget, exc_max_len, rounds=2):
    """Global exception carving (base_mask=None) across all currently predicted rows `pred`, distributing
    any profitable global exception onto every existing rule whose effective mask intersects it so that
    `apply_decision_list(P, rules)` stays bit-for-bit equal to `pred`."""
    checked = 0
    for _ in range(rounds):
        fp_count = int((pred & ~y).sum())
        if fp_count == 0 or not rules:
            break
        g_order = list(np.argsort(-benign_enrichment(P, y, pred)))
        g_exc, s_g, ng = _search_exception(P, y, pred, None, g_order, budget=budget, max_len=exc_max_len)
        checked += ng
        if g_exc and s_g > cur_f1 + 1e-6:
            g_mask = _conj_mask(P, g_exc)
            pred = pred & ~g_mask
            for rc, rexc in rules:
                rm = _conj_mask(P, rc)
                for e in rexc:
                    rm = rm & ~_conj_mask(P, e)
                if (rm & g_mask).any() and g_exc not in rexc:
                    rexc.append(g_exc)
            cur_f1 = s_g
        else:
            break
    return pred, cur_f1, checked


def learn_decision_list(P, y, max_rules=5, budget=4000, max_len=3, exc_max_len=2):
    """Learn an ordered decision list supporting `AND NOT` exception clauses:
        [(pos_conj, [exc_conj_1, ...]), ...]
    1. Generates recall-oriented positive conjunction candidates (spanning F1, F2.5, F5) on uncovered rows
       so broad high-recall rules are considered BEFORE exception carving.
    2. Carves local `AND NOT` exceptions on each candidate using directed benign-enrichment ranking
       (never symmetric mutual_info) and selects the best post-exception rule.
    3. Wires global exception carving (`base_mask=None`) across the accumulated decision list to prune
       cross-rule false positives while preserving `apply_decision_list(P, rules) == pred`.
    """
    y = np.asarray(y, dtype=bool)
    pos = int(y.sum())
    rules, pred, checked = [], np.zeros(len(y), dtype=bool), 0
    cur_f1 = 0.0
    for _ in range(max_rules):
        uncov = ~pred
        if not (uncov & y).any():
            break
        # Directed fraud-enrichment ranking for positive rule discovery
        pos_order = list(np.argsort(-benign_enrichment(P, ~y, uncov)))
        cand_pool, seen_c = [], set()
        for beta in (1.0, 2.5, 5.0):
            cands, n1 = _search_rule_candidates(
                P, y, pred, pos_order, budget=max(300, budget // 3), max_len=max_len, beta=beta, top_m=3
            )
            checked += n1
            for c in cands:
                if c not in seen_c:
                    seen_c.add(c)
                    cand_pool.append(c)
        if not cand_pool:
            break
        best_choice = None
        exc_budget = max(300, budget // max(2, len(cand_pool)))
        for conj in cand_pool:
            base = _conj_mask(P, conj)
            excs, eff, s_after, n2 = _carve_local_exceptions(P, y, pred, base, exc_budget, exc_max_len)
            checked += n2
            complexity = len(conj) + sum(len(e) for e in excs)
            key = (s_after, -complexity)
            if best_choice is None or key > best_choice[0]:
                best_choice = (key, conj, excs, eff, s_after)
        _, best_conj, best_excs, best_eff, best_s = best_choice
        if best_s <= cur_f1 + 1e-6:
            break
        rules.append((best_conj, best_excs))
        pred = pred | best_eff
        tp = int((pred & y).sum())
        cur_f1 = f1(tp, int(pred.sum()) - tp, pos - tp)
        if len(rules) >= 2:
            pred, cur_f1, ng = _carve_global_exceptions(
                P, y, pred, rules, cur_f1, budget=max(300, budget // 2), exc_max_len=exc_max_len, rounds=1
            )
            checked += ng
    if rules:
        pred, cur_f1, ng = _carve_global_exceptions(
            P, y, pred, rules, cur_f1, budget=max(300, budget // 2), exc_max_len=exc_max_len, rounds=2
        )
        checked += ng
    return rules, checked


def apply_decision_list(P, rules):
    """Evaluate a decision list [(pos_conj, [exc_conj, ...]), ...] -> bool mask."""
    out = np.zeros(P.shape[1], dtype=bool)
    for conj, excs in rules:
        m = _conj_mask(P, conj)
        for exc in excs:
            m = m & ~_conj_mask(P, exc)
        out |= m
    return out


def format_decision_list(rules, names, target="fraud"):
    """Exact deterministic English rule rendering (zero LLM paraphrase hallucination risk)."""
    lines = []
    for conj, excs in rules:
        pos_s = " AND ".join(names[j] for j in conj)
        if excs:
            exc_s = " AND ".join(f"NOT ({' AND '.join(names[j] for j in e)})" for e in excs)
            lines.append(f"IF ({pos_s}) AND {exc_s} THEN {target}")
        else:
            lines.append(f"IF {pos_s} THEN {target}")
    return lines


# ------------------------------------------------------------------------------------------- sequences
def tokens(d):
    """Token per payment: category x amount quartile of the training period (60 symbols)."""
    cats = sorted(d.category.unique())
    ci = d.category.map({c: i for i, c in enumerate(cats)}).values
    qs = np.quantile(d[d.period == 0].amount, [0.25, 0.5, 0.75])
    ai = np.searchsorted(qs, d.amount.values, side="right")
    return ci * 4 + ai, len(cats) * 4
