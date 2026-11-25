"""Second study: a shared harness for many proposers.

A *protocol* says what the proposer sees at each search node (a row of small integers):
  prefix : task features + the prefix tokens + depth           (what the first study used)
  exec   : features of (current intermediate lists -> target) + previous token + depth
           i.e. the interpreter carries the state, the proposer only judges "what next?"
  exec2  : exec + the token before the previous one
A *policy* maps a row to a distribution over next actions. Every policy is searched with the
same best-first search; cost unit = one executed prefix ("candidate").
"""
import heapq
import itertools
import time
import warnings

import numpy as np
import scipy.sparse as sp

from dsl import FUNCS, NPRIM, MAXLEN, FEAT_CARD, VAL_CAP, features

START = NPRIM            # "no previous token" / blank
EPS = 0.02


# ----------------------------------------------------------------------------- protocols
class Proto:
    def __init__(self, name, featurizer=None, feat_card=None):
        self.name = name
        self.featurize = featurizer or features
        fc = list(feat_card or FEAT_CARD)
        self.kind = name.split(":")[0]
        if self.kind == "prefix":
            self.cards = list(FEAT_CARD) + [NPRIM + 1] * MAXLEN + [MAXLEN]
        elif self.kind == "exec":
            self.cards = fc + [NPRIM + 1, MAXLEN]
        elif self.kind == "exec2":
            self.cards = fc + [NPRIM + 1, NPRIM + 1, MAXLEN]
        elif self.kind == "exec0":                      # no token history at all
            self.cards = fc + [MAXLEN]
        else:
            raise ValueError(name)

    def row(self, task_feat, prefix, cur, outs):
        d = len(prefix)
        if self.kind == "prefix":
            return tuple(task_feat) + tuple(prefix) + (START,) * (MAXLEN - d) + (d,)
        f = tuple(self.featurize(cur, outs))
        if self.kind == "exec0":
            return f + (d,)
        prev = prefix[-1] if d else START
        if self.kind == "exec":
            return f + (prev, d)
        return f + (prev, prefix[-2] if d > 1 else START, d)

    def rows_from_task(self, t):
        """Training rows along the reference program (one per step)."""
        rows, ys, cur, prefix = [], [], t["ins"], ()
        for tok in t["prog"]:
            if cur == t["outs"]:
                break
            rows.append(self.row(t["feat"], prefix, cur, t["outs"]))
            ys.append(tok)
            cur = [FUNCS[tok](x) for x in cur]
            prefix += (tok,)
        return rows, ys

    def dataset(self, tasks):
        X, y = [], []
        for t in tasks:
            r, l = self.rows_from_task(t)
            X += r
            y += l
        return np.array(X, dtype=np.int64), np.array(y, dtype=np.int64)


class OneHot:
    def __init__(self, cards, pairs=False):
        self.cards = np.array(cards)
        self.off = np.concatenate([[0], np.cumsum(cards)])[:-1]
        self.dim1 = int(sum(cards))
        self.pairs = pairs
        if pairs:
            I, J = np.triu_indices(len(cards), 1)
            self.I, self.J = I, J
            sizes = self.cards[I] * self.cards[J]
            self.poff = self.dim1 + np.concatenate([[0], np.cumsum(sizes)])[:-1]
            self.dim = int(self.dim1 + sizes.sum())
        else:
            self.dim = self.dim1

    def idx(self, row):
        row = np.asarray(row)
        a = self.off + row
        if not self.pairs:
            return a
        return np.concatenate([a, self.poff + row[self.I] * self.cards[self.J] + row[self.J]])

    def matrix(self, X):
        n = X.shape[0]
        cols = self.off[None, :] + X
        if self.pairs:
            cols = np.concatenate([cols, self.poff[None, :] + X[:, self.I] * self.cards[self.J][None, :] + X[:, self.J]], axis=1)
        k = cols.shape[1]
        return sp.csr_matrix((np.ones(n * k, dtype=np.float32), cols.ravel(), np.arange(0, n * k + 1, k)), shape=(n, self.dim))


def _softmax(s):
    s = s - s.max()
    p = np.exp(s)
    return p / p.sum()


# ----------------------------------------------------------------------------- policies
class Blind:
    name = "blind"

    def fit(self, X, y, Xv, yv, cards):
        return self

    def p(self, row):
        return np.full(NPRIM, 1.0 / NPRIM)


class NaiveBayes:
    name = "naive_bayes"

    def fit(self, X, y, Xv, yv, cards):
        self.oh = OneHot(cards)
        C = np.zeros((self.oh.dim, NPRIM))
        for k in range(X.shape[1]):
            np.add.at(C, (self.oh.off[k] + X[:, k], y), 1.0)
        cls = np.bincount(y, minlength=NPRIM).astype(float)
        seg = np.repeat(np.arange(len(cards)), cards)
        best = (np.inf, None)
        for alpha in (0.02, 0.1, 0.5, 2.0):
            T = np.log((C + alpha) / (cls[None, :] + alpha * np.array(cards)[seg][:, None]))
            prior = np.log((cls + 1.0) / (cls.sum() + NPRIM))
            self.T, self.prior = T, prior
            nll = nll_rows(self, Xv, yv)
            if nll < best[0]:
                best = (nll, (T, prior, alpha))
        self.T, self.prior, self.alpha = best[1]
        return self

    def p(self, row):
        return _softmax(self.prior + self.T[self.oh.off + np.asarray(row)].sum(0))


class AODE:
    """Averaged one-dependence estimators: naive Bayes relaxed so that every feature in turn acts as a
    'super-parent' of all the others; the estimates are averaged. Pure counting (pair co-occurrence
    tables), so it trains in one pass and can be updated one example at a time."""
    name = "aode_counts"

    def __init__(self, alpha=None):
        self.alpha_fixed = alpha

    def fit(self, X, y, Xv, yv, cards):
        self.oh = OneHot(cards)
        self.cards = np.array(cards)
        self.M = np.zeros((self.oh.dim, self.oh.dim, NPRIM))
        A = self.oh.matrix(X).astype(np.float64)
        for c in range(NPRIM):
            Ac = A[y == c]
            if Ac.shape[0]:
                self.M[:, :, c] = (Ac.T @ Ac).toarray()
        self.n = float(len(y))
        if self.alpha_fixed is not None:
            self.alpha = self.alpha_fixed
            return self
        sub = np.random.default_rng(0).choice(len(yv), min(1500, len(yv)), replace=False) if len(yv) else []
        best = (np.inf, 0.5)
        for alpha in (0.05, 0.2, 1.0):
            self.alpha = alpha
            nll = nll_rows(self, Xv[sub], yv[sub]) if len(sub) else 0.0
            if nll < best[0]:
                best = (nll, alpha)
        self.alpha = best[1]
        return self

    def init_empty(self, cards, alpha=0.2):
        self.oh = OneHot(cards)
        self.cards = np.array(cards)
        self.M = np.zeros((self.oh.dim, self.oh.dim, NPRIM))
        self.n, self.alpha = 0.0, alpha
        return self

    def add(self, row, label):
        """Online update with one (row, label) example."""
        idx = self.oh.off + np.asarray(row)
        self.M[idx[:, None], idx[None, :], label] += 1.0
        self.n += 1.0

    def p(self, row):
        idx = self.oh.off + np.asarray(row)
        S = self.M[idx[:, None], idx[None, :], :]                      # (N, N, C) pair counts
        N = len(idx)
        diag = S[np.arange(N), np.arange(N), :]                         # n(y, x_i)
        a = self.alpha
        lp = np.log(diag + a) - np.log(self.n + a * NPRIM * self.cards[:, None])
        lc = np.log(S + a) - np.log(diag[:, None, :] + a * self.cards[None, :, None])
        lp = lp + lc.sum(1) - lc[np.arange(N), np.arange(N), :]         # sum over children j != i
        mx = lp.max(0)
        s = mx + np.log(np.exp(lp - mx).sum(0))                         # average over super-parents
        return _softmax(s)


class LogLinear:
    """Maximum-entropy (multinomial logistic) model on one-hot inputs, optionally with all pairwise
    conjunctions. Convex, no hidden units."""

    def __init__(self, pairs=False, Cs=(0.5, 4.0)):
        self.pairs, self.Cs = pairs, Cs
        self.name = "loglinear_pairs" if pairs else "loglinear"

    def fit(self, X, y, Xv, yv, cards):
        from sklearn.linear_model import LogisticRegression
        self.oh = OneHot(cards, self.pairs)
        A = self.oh.matrix(X)
        best = (np.inf, None)
        clf = LogisticRegression(C=self.Cs[0], max_iter=150, warm_start=True)
        for C in self.Cs:
            clf.set_params(C=C)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                clf.fit(A, y)
            W = np.full((self.oh.dim, NPRIM), 0.0)
            b = np.full(NPRIM, -30.0)
            W[:, clf.classes_] = clf.coef_.T
            b[clf.classes_] = clf.intercept_
            self.W, self.b = W, b
            nll = nll_rows(self, Xv, yv)
            if nll < best[0]:
                best = (nll, (W.copy(), b.copy(), C))
        self.W, self.b, self.C = best[1]
        return self

    def p(self, row):
        return _softmax(self.b + self.W[self.oh.idx(row)].sum(0))


class Boosted:
    """Gradient-boosted decision trees (LightGBM), categorical splits, early-stopped on validation."""
    name = "boosted_trees"

    def __init__(self, rounds=400, leaves=31, lr=0.1, numeric=0):
        self.rounds, self.leaves, self.lr, self.numeric = rounds, leaves, lr, numeric

    def fit(self, X, y, Xv, yv, cards):
        import lightgbm as lgb
        cat = list(range(self.numeric, X.shape[1]))      # first `numeric` columns are raw numbers
        # make sure every class id is present so the output has NPRIM columns
        miss = [c for c in range(NPRIM) if c not in set(y.tolist())]
        if miss:
            X = np.vstack([X, np.repeat(X[:1], len(miss), 0)])
            y = np.concatenate([y, miss])
        dtr = lgb.Dataset(X, y, categorical_feature=cat, free_raw_data=False)
        dva = lgb.Dataset(Xv, yv, categorical_feature=cat, reference=dtr)
        params = dict(objective="multiclass", num_class=NPRIM, learning_rate=self.lr, num_leaves=self.leaves,
                      min_data_in_leaf=5, feature_fraction=0.8, bagging_fraction=0.8, bagging_freq=1,
                      lambda_l2=1.0, cat_smooth=5, min_data_per_group=5, verbose=-1, num_threads=1, seed=0)
        self.bst = lgb.train(params, dtr, num_boost_round=self.rounds, valid_sets=[dva],
                             callbacks=[lgb.early_stopping(25, verbose=False)])
        self.best_it = self.bst.best_iteration
        return self

    def p(self, row):
        return self.bst.predict(np.asarray(row, dtype=np.float64)[None, :], num_iteration=self.best_it)[0]

    def p_batch(self, X):
        return self.bst.predict(np.asarray(X, dtype=np.float64), num_iteration=self.best_it)


class HammingMemory:
    """Associative memory: every stored row votes for its labels with weight exp(-beta * Hamming distance).
    This is exact nearest-neighbour retrieval, the noise-free limit of hypervector similarity search."""
    name = "assoc_memory"

    def fit(self, X, y, Xv, yv, cards):
        U, inv = np.unique(X, axis=0, return_inverse=True)
        LC = np.zeros((U.shape[0], NPRIM))
        np.add.at(LC, (inv.ravel(), y), 1.0)
        self.U, self.LC = U.astype(np.int16), LC
        sub = np.random.default_rng(0).choice(len(yv), min(600, len(yv)), replace=False)
        best = (np.inf, None)
        for beta in (1.0, 2.0, 4.0):
            self.beta = beta
            nll = nll_rows(self, Xv[sub], yv[sub])
            if nll < best[0]:
                best = (nll, beta)
        self.beta = best[1]
        return self

    def p(self, row):
        d = (self.U != np.asarray(row, dtype=np.int16)).sum(1)
        w = np.exp(-self.beta * (d - d.min()))
        s = w @ self.LC + 1e-3
        return s / s.sum()


class Hypervector:
    """Hyperdimensional prototype classifier: a row is the bundle of role-value hypervectors, a class
    prototype is the bundle of its training rows, prediction is cosine similarity (single pass)."""
    name = "hypervector"

    def __init__(self, D=2048):
        self.D = D

    def fit(self, X, y, Xv, yv, cards):
        rng = np.random.default_rng(0)
        self.oh = OneHot(cards)
        self.H = rng.choice([-1.0, 1.0], size=(self.oh.dim, self.D))
        C = np.zeros((self.oh.dim, NPRIM))
        for k in range(X.shape[1]):
            np.add.at(C, (self.oh.off[k] + X[:, k], y), 1.0)
        P = C.T @ self.H                                    # (classes, D) = bundle of all rows of a class
        self.P = P / (np.linalg.norm(P, axis=1, keepdims=True) + 1e-12)
        best = (np.inf, None)
        sub = np.random.default_rng(0).choice(len(yv), min(1500, len(yv)), replace=False)
        for tau in (10.0, 20.0, 40.0, 80.0):
            self.tau = tau
            nll = nll_rows(self, Xv[sub], yv[sub])
            if nll < best[0]:
                best = (nll, tau)
        self.tau = best[1]
        return self

    def p(self, row):
        e = self.H[self.oh.off + np.asarray(row)].sum(0)
        return _softmax(self.tau * (self.P @ e) / (np.linalg.norm(e) + 1e-12))


class Neural:
    """Neural baseline for whatever protocol is in use: 2x256 ReLU MLP, Adam + backprop."""
    name = "neural_mlp"

    def __init__(self, hidden=(256, 256), seed=0, max_epochs=60, patience=5):
        self.hidden, self.seed, self.max_epochs, self.patience = hidden, seed, max_epochs, patience

    def fit(self, X, y, Xv, yv, cards):
        from sklearn.neural_network import MLPClassifier
        self.oh = OneHot(cards)
        A, Av = self.oh.matrix(X), self.oh.matrix(Xv)
        clf = MLPClassifier(hidden_layer_sizes=self.hidden, batch_size=256, learning_rate_init=1e-3,
                            random_state=self.seed)
        best, bad, bw = np.inf, 0, None
        for ep in range(self.max_epochs):
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                clf.partial_fit(A, y, classes=np.arange(NPRIM))
            P = clf.predict_proba(Av)
            va = -np.mean(np.log(P[np.arange(len(yv)), yv] + 1e-12))
            if va < best - 1e-4:
                best, bad = va, 0
                bw = ([w.astype(np.float64) for w in clf.coefs_], [b.astype(np.float64) for b in clf.intercepts_])
            else:
                bad += 1
                if bad >= self.patience:
                    break
        self.W, self.b = bw
        return self

    def p(self, row):
        h = np.maximum(self.b[0] + self.W[0][self.oh.off + np.asarray(row)].sum(0), 0.0)
        for W, b in zip(self.W[1:-1], self.b[1:-1]):
            h = np.maximum(h @ W + b, 0.0)
        return _softmax(h @ self.W[-1] + self.b[-1])


class OnlineNeural:
    """Online neural comparator: after every new solution, `steps` Adam steps on the new rows plus a
    replay sample of old rows (same 2x256 MLP)."""
    name = "neural_online"

    def __init__(self, cards, seed=0, steps=5, replay=128):
        from sklearn.neural_network import MLPClassifier
        self.oh = OneHot(cards)
        self.clf = MLPClassifier(hidden_layer_sizes=(256, 256), learning_rate_init=1e-3, random_state=seed)
        self.X, self.y, self.steps, self.replay = [], [], steps, replay
        self.rng = np.random.default_rng(seed)
        self.ready = False

    def add_many(self, rows, ys):
        new_X, new_y = [list(r) for r in rows], list(ys)
        for _ in range(self.steps):
            bx, by = list(new_X), list(new_y)
            if self.X:
                pick = self.rng.integers(0, len(self.X), min(self.replay, len(self.X)))
                bx += [self.X[i] for i in pick]
                by += [self.y[i] for i in pick]
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                self.clf.partial_fit(self.oh.matrix(np.array(bx)), np.array(by), classes=np.arange(NPRIM))
        self.X += new_X
        self.y += new_y
        self.ready = True

    def p(self, row):
        if not self.ready:
            return np.full(NPRIM, 1.0 / NPRIM)
        W, b = self.clf.coefs_, self.clf.intercepts_
        h = np.maximum(b[0] + W[0][self.oh.off + np.asarray(row)].sum(0), 0.0)
        for Wk, bk in zip(W[1:-1], b[1:-1]):
            h = np.maximum(h @ Wk + bk, 0.0)
        return _softmax(h @ W[-1] + b[-1])


class Ensemble:
    """Geometric mean of member distributions (product of experts)."""

    def __init__(self, members, name="ensemble"):
        self.members, self.name = members, name

    def fit(self, X, y, Xv, yv, cards):
        return self

    def p(self, row):
        s = sum(np.log(m.p(row) + 1e-9) for m in self.members) / len(self.members)
        return _softmax(s)


def nll_rows(model, X, y):
    """Mean -log p(label | row) in nats, with the same smoothing the search uses."""
    cache, tot = {}, 0.0
    for r, c in zip(map(tuple, X), y):
        if r not in cache:
            cache[r] = model.p(r)
        tot -= np.log((1 - EPS) * cache[r][c] + EPS / NPRIM)
    return tot / len(y)


# ----------------------------------------------------------------------------- search
def lab_search(policy, proto, task, budget, dedupe=True, forbid=None, cache=None, eps=EPS,
               step_cost=0.0, stg=None, kappa=1.0):
    """Best-first over prefixes by prefix probability. Returns (candidates used or None, program).
    Sound pruning shared by all policies: (i) an intermediate list shorter than its target can never
    recover; (ii) with dedupe, a state already reached at the same or smaller depth is not expanded;
    (iii) `forbid` holds token pairs/triples that the rule discovery found reducible to a smaller program."""
    ins, outs, tf = task["ins"], task["outs"], task["feat"]
    tgt = [len(o) for o in outs]
    tick = itertools.count()
    heap, seen = [], {}
    cache = {} if cache is None else cache

    def expand(prefix, cur, nlp):
        row = proto.row(tf, prefix, cur, outs)
        p = cache.get(row)
        if p is None:
            p = -np.log((1 - eps) * policy.p(row) + eps / NPRIM) + step_cost
            if stg is not None:            # penalise states that look further away than the depth left
                q = stg.p(row[:stg.nfeat])[: MAXLEN - len(prefix)].sum()
                p = p - kappa * np.log(q + 0.02)
            cache[row] = p
        if forbid is not None and prefix:
            f2, f3 = forbid["forbid2"], forbid["forbid3"]
            prev = prefix[-1]
            pp = prefix[-2] if len(prefix) > 1 else None
            for s in range(NPRIM):
                if (prev, s) in f2 or (pp is not None and (pp, prev, s) in f3):
                    continue
                heapq.heappush(heap, (nlp + p[s], next(tick), cur, s, prefix))
            return
        for s in range(NPRIM):
            heapq.heappush(heap, (nlp + p[s], next(tick), cur, s, prefix))

    expand((), ins, 0.0)
    n = 0
    while heap and n < budget:
        nlp, _, pcur, s, pprefix = heapq.heappop(heap)
        n += 1
        f = FUNCS[s]
        cur, ok = [], True
        for x, lt in zip(pcur, tgt):
            y = f(x)
            if len(y) < lt or (y and max(max(y), -min(y)) > VAL_CAP):
                ok = False
                break
            cur.append(y)
        if not ok:
            continue
        prefix = pprefix + (s,)
        if cur == outs:
            return n, prefix
        d = len(prefix)
        if d >= MAXLEN:
            continue
        if dedupe:
            key = tuple(map(tuple, cur))
            if seen.get(key, 99) <= d:
                continue
            seen[key] = d
        expand(prefix, cur, nlp)
    return None, None


def fitness_search(task, budget, lam=1.0):
    """No learning at all: greedy best-first on distance between the current lists and the target."""
    ins, outs = task["ins"], task["outs"]
    tgt = [len(o) for o in outs]

    def dist(cur):
        tot = 0
        for c, o in zip(cur, outs):
            tot += len(c) - len(o)
            tot += sum(1 for a, b in zip(c, o) if a != b)
        return tot
    tick = itertools.count()
    heap = [(dist(ins), next(tick), ins, ())]
    seen, n = {}, 0
    while heap and n < budget:
        _, _, pcur, prefix = heapq.heappop(heap)
        if len(prefix) >= MAXLEN:
            continue
        for s in range(NPRIM):
            if n >= budget:
                break
            n += 1
            f = FUNCS[s]
            cur, ok = [], True
            for x, lt in zip(pcur, tgt):
                y = f(x)
                if len(y) < lt or (y and max(max(y), -min(y)) > VAL_CAP):
                    ok = False
                    break
                cur.append(y)
            if not ok:
                continue
            if cur == outs:
                return n, prefix + (s,)
            key = tuple(map(tuple, cur))
            d = len(prefix) + 1
            if seen.get(key, 99) <= d:
                continue
            seen[key] = d
            heapq.heappush(heap, (dist(cur) + lam * d, next(tick), cur, prefix + (s,)))
    return None, None


def evaluate(policy, proto, tasks, budget, dedupe=True, forbid=None, **kw):
    t0 = time.time()
    cache = {}
    res = [lab_search(policy, proto, t, budget, dedupe=dedupe, forbid=forbid, cache=cache, **kw) for t in tasks]
    return [r[0] for r in res], [r[1] for r in res], time.time() - t0


class StepsToGo:
    """Naive-Bayes estimate of how many steps remain, from the state features alone."""

    def fit(self, proto, tasks):
        X, R = [], []
        for t in tasks:
            rows, ys = proto.rows_from_task(t)
            for j, r in enumerate(rows):
                X.append(r[: len(proto.cards) - (len(proto.cards) - self._nf(proto))])
                R.append(len(rows) - j - 1)
        X, R = np.array(X), np.array(R)
        self.nfeat = X.shape[1]
        cards = proto.cards[: self.nfeat]
        self.oh = OneHot(cards)
        Cn = np.zeros((self.oh.dim, MAXLEN))
        for k in range(self.nfeat):
            np.add.at(Cn, (self.oh.off[k] + X[:, k], R), 1.0)
        cls = np.bincount(R, minlength=MAXLEN).astype(float)
        seg = np.repeat(np.arange(self.nfeat), cards)
        self.T = np.log((Cn + 0.5) / (cls[None, :] + 0.5 * np.array(cards)[seg][:, None]))
        self.prior = np.log((cls + 1.0) / (cls.sum() + MAXLEN))
        return self

    @staticmethod
    def _nf(proto):
        return len(proto.cards) - {"exec": 2, "exec2": 3, "exec0": 1}[proto.kind]

    def p(self, feats):
        return _softmax(self.prior + self.T[self.oh.off + np.asarray(feats)].sum(0))


def relabel(policy, proto, tasks, budget=300):
    """Expert iteration: replace each reference program by the solution the current policy finds itself."""
    out, changed, cache = [], 0, {}
    for t in tasks:
        c, prog = lab_search(policy, proto, t, budget, cache=cache)
        if prog is not None and list(prog) != list(t["prog"]):
            out.append(dict(t, prog=list(prog)))
            changed += 1
        else:
            out.append(t)
    return out, changed


def ref_bits(policy, proto, tasks):
    X, y = proto.dataset(tasks)
    return nll_rows(policy, X, y) * len(y) / len(tasks) / np.log(2)


def profile(cands, budgets=(100, 1000, 3000)):
    n = len(cands)
    return [round(100.0 * sum(1 for c in cands if c is not None and c <= b) / n, 1) for b in budgets]
