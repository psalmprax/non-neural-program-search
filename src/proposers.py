"""Baseline proposers, the shared best-first search, and shared evaluation helpers.

Every proposer exposes the same three calls, so search and scoring are identical for all:
    root(feat) -> state
    probs(state, depth) -> (p over V tokens [index NPRIM = END], aux)
    child(aux, depth, token) -> state after appending `token` at position `depth`
"""
import heapq
import itertools
import time
import warnings

import numpy as np

from dsl import FUNCS, NPRIM, V, MAXLEN, END, FEAT_CARD, VAL_CAP, pad
from chain import Chain, Batch

EPS = 0.02          # uniform smoothing applied to every proposer, in search and in scoring
FEAT_OFF = np.concatenate([[0], np.cumsum(FEAT_CARD)])
NF = int(FEAT_OFF[-1])                     # 43 one-hot feature inputs
TOK_OFF = NF                               # then MAXLEN * NPRIM prefix one-hots
POS_OFF = NF + MAXLEN * NPRIM              # then MAXLEN position one-hots
NIN = POS_OFF + MAXLEN


class Uniform:
    name = "blind"

    def root(self, feat):
        return None

    def probs(self, state, depth):
        return np.full(V, 1.0 / V), None

    def child(self, aux, depth, s):
        return None


def mlp_rows(tasks, featurize=None):
    """One training row per (task, position): predict the next token (or END)."""
    X, y = [], []
    for t in tasks:
        prog = t["prog"]
        base = np.zeros(NIN, dtype=np.float32) if featurize is None else None
        if featurize is None:
            for k, f in enumerate(t["feat"]):
                base[FEAT_OFF[k] + f] = 1.0
        n_pos = len(prog) + (1 if len(prog) < MAXLEN else 0)
        for j in range(n_pos):
            x = base.copy()
            for i in range(j):
                x[TOK_OFF + i * NPRIM + prog[i]] = 1.0
            x[POS_OFF + j] = 1.0
            X.append(x)
            y.append(prog[j] if j < len(prog) else END)
    return np.asarray(X), np.asarray(y)


class MLPProposer:
    """Neural baseline: 2-hidden-layer ReLU MLP trained with Adam + backprop (scikit-learn),
    early-stopped on validation log-loss. Same inputs as the tensor network."""
    name = "neural_mlp"

    def __init__(self, hidden=(256, 256), seed=0):
        self.hidden, self.seed = hidden, seed

    def n_params(self):
        return sum(w.size for w in self.W) + sum(b.size for b in self.b)

    def fit(self, train, val, max_epochs=80, patience=6, verbose=False):
        from sklearn.neural_network import MLPClassifier
        t0 = time.time()
        Xtr, ytr = mlp_rows(train)
        Xva, yva = mlp_rows(val)
        clf = MLPClassifier(hidden_layer_sizes=self.hidden, batch_size=256, learning_rate_init=1e-3,
                            random_state=self.seed, shuffle=True)
        classes = np.arange(V)
        best, bad, best_w, hist = np.inf, 0, None, []
        for ep in range(max_epochs):
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                clf.partial_fit(Xtr, ytr, classes=classes)
            P = clf.predict_proba(Xva)
            va = -np.mean(np.log(P[np.arange(len(yva)), yva] + 1e-12))
            hist.append((ep, va, time.time() - t0))
            if verbose:
                print(f"  epoch {ep:3d}  val row-nll {va:.4f}  t={time.time()-t0:.0f}s", flush=True)
            if va < best - 1e-4:
                best, bad = va, 0
                best_w = ([w.copy() for w in clf.coefs_], [b.copy() for b in clf.intercepts_])
            else:
                bad += 1
                if bad >= patience:
                    break
        self.W = [w.astype(np.float64) for w in best_w[0]]
        self.b = [b.astype(np.float64) for b in best_w[1]]
        return hist

    def root(self, feat):
        z = self.b[0] + self.W[0][POS_OFF]
        for k, f in enumerate(feat):
            z = z + self.W[0][FEAT_OFF[k] + f]
        return z

    def probs(self, z, depth):
        h = np.maximum(z, 0.0)
        for W, b in zip(self.W[1:-1], self.b[1:-1]):
            h = np.maximum(h @ W + b, 0.0)
        o = h @ self.W[-1] + self.b[-1]
        o -= o.max()
        p = np.exp(o)
        return p / p.sum(), z

    def child(self, z, depth, s):
        z = z + self.W[0][TOK_OFF + depth * NPRIM + s] - self.W[0][POS_OFF + depth]
        if depth + 1 < MAXLEN:
            z = z + self.W[0][POS_OFF + depth + 1]
        return z


def make_batch(tasks):
    F = np.array([t["feat"] for t in tasks])
    T = np.array([pad(t["prog"]) for t in tasks])
    return Batch(F, T, FEAT_CARD, V)


# ----------------------------------------------------------------------------
# Shared scoring: log-probability of the reference program under a proposer
# ----------------------------------------------------------------------------
def prog_logp(prop, feat, prog, eps=EPS):
    st, lp = prop.root(feat), 0.0
    toks = list(prog) + ([END] if len(prog) < MAXLEN else [])
    for j, t in enumerate(toks):
        p, aux = prop.probs(st, j)
        lp += np.log((1 - eps) * p[t] + eps / V)
        if t != END and j + 1 < MAXLEN:
            st = prop.child(aux, j, t)
    return lp


def bits_per_program(prop, tasks, eps=EPS):
    return float(-np.mean([prog_logp(prop, t["feat"], t["prog"], eps) for t in tasks]) / np.log(2))


# ----------------------------------------------------------------------------
# Shared search: best-first over program prefixes, ordered by prefix probability.
# Cost unit = one executed prefix ("candidate"). Every executed prefix is checked as a
# full program. Sound pruning used by all methods: no primitive lengthens a list, so a
# prefix whose intermediate list is already shorter than its target is dropped.
# ----------------------------------------------------------------------------
def search(prop, task, budget, eps=EPS):
    ins, outs = task["ins"], task["outs"]
    tgt = [len(o) for o in outs]
    tick = itertools.count()
    heap = []

    def expand(state, depth, cur, nlp, prog):
        p, aux = prop.probs(state, depth)
        lp = -np.log((1 - eps) * p[:NPRIM] + eps / V)
        for s in range(NPRIM):
            heapq.heappush(heap, (nlp + lp[s], next(tick), depth, cur, s, aux, prog))

    expand(prop.root(task["feat"]), 0, ins, 0.0, ())
    n = 0
    while heap and n < budget:
        nlp, _, depth, pcur, s, aux, pprog = heapq.heappop(heap)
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
        prog = pprog + (s,)
        if cur == outs:
            return n, prog
        if depth + 1 < MAXLEN:
            expand(prop.child(aux, depth, s), depth + 1, cur, nlp, prog)
    return None, None


def run_search(prop, tasks, budget, eps=EPS):
    """Returns list of candidates-to-solution (None if unsolved), programs, and seconds used."""
    t0 = time.time()
    res = [search(prop, t, budget, eps) for t in tasks]
    return [r[0] for r in res], [r[1] for r in res], time.time() - t0
