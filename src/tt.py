"""Tensor-train policies that read all the evidence at every step.

score(x) = (A_1[x_1] A_2[x_2] ... A_N[x_N]) W          one small matrix per input value, then a read-out
  readout="softmax": p = softmax(score)                 ("exponential machine": a polynomial log-linear model
                                                         with ALL orders of feature interaction, weights in TT form)
  readout="born"   : p = score^2 / sum(score^2)         (amplitudes, interference)

Because the score is linear in every single core, the softmax loss is CONVEX in each core. Training is
alternating convex optimisation: sweep right-to-left, solve one core at a time (a few L-BFGS iterations
on that core alone, everything else frozen), early-stop on validation loss. No end-to-end backprop.
With bond >= classes+1 the train can be initialised to reproduce the plain log-linear model exactly,
so the sweeps can only add interactions on top of it.
"""
import time

import numpy as np
from scipy.optimize import minimize

from dsl import NPRIM
from lab import OneHot, LogLinear, _softmax, EPS

C = NPRIM


def _groups(col, card):
    return [(v, np.nonzero(col == v)[0]) for v in range(card) if np.any(col == v)]


class Agg:
    """Distinct rows with label-count matrix."""

    def __init__(self, X, y, cards):
        self.U, inv = np.unique(X, axis=0, return_inverse=True)
        self.m = self.U.shape[0]
        self.LC = np.zeros((self.m, C))
        np.add.at(self.LC, (inv.ravel(), y), 1.0)
        self.cnt = self.LC.sum(1)
        self.n = float(len(y))
        self.g = [_groups(self.U[:, k], d) for k, d in enumerate(cards)]


class TT:
    def __init__(self, chi=32, readout="softmax", init="loglinear", lam=1e-4, inner=8, max_sweeps=12,
                 patience=2, seed=0, order=None, name=None):
        self.chi, self.readout, self.init, self.lam = chi, readout, init, lam
        self.inner, self.max_sweeps, self.patience, self.seed = inner, max_sweeps, patience, seed
        self.order = order
        self.name = name or f"tt_{readout}_chi{chi}"

    # -------------------------------------------------------------- loss pieces
    def _loss_grad_f(self, f, D):
        """loss (mean nats) and d loss / d scores for aggregated rows."""
        if self.readout == "softmax":
            z = f - f.max(1, keepdims=True)
            lse = np.log(np.exp(z).sum(1, keepdims=True))
            logp = z - lse
            loss = -(D.LC * logp).sum() / D.n
            g = (D.cnt[:, None] * np.exp(logp) - D.LC) / D.n
        else:
            f2 = f * f + 1e-300
            s = f2.sum(1, keepdims=True)
            loss = -(D.LC * (np.log(f2) - np.log(s))).sum() / D.n
            fs = np.where(np.abs(f) < 1e-12, np.where(f < 0, -1e-12, 1e-12), f)
            g = (-2.0 * D.LC / fs + 2.0 * D.cnt[:, None] * f / s) / D.n
        return loss, g

    def _forward(self, D, upto=None):
        l = np.ones((D.m, 1))
        ls = [l]
        for k in range(self.N if upto is None else upto):
            out = np.zeros((D.m, self.A[k].shape[2]))
            for v, idx in D.g[k]:
                out[idx] = l[idx] @ self.A[k][:, v, :]
            l = out
            ls.append(l)
        return ls

    def loss(self, D):
        return self._loss_grad_f(self._forward(D)[-1] @ self.W, D)[0]

    # -------------------------------------------------------------- training
    def fit(self, X, y, Xv, yv, cards):
        t0 = time.time()
        if self.order is not None:
            X, Xv, cards = X[:, self.order], Xv[:, self.order], [cards[i] for i in self.order]
        self.cards, self.N = list(cards), len(cards)
        rng = np.random.default_rng(self.seed)
        chi = self.chi
        D, Dv = Agg(X, y, cards), Agg(Xv, yv, cards)
        eye = np.eye(chi)
        self.A = [np.stack([eye.copy() for _ in range(d)], axis=1) for d in cards]
        self.A[0] = self.A[0][:1]                                     # first core is a row vector
        if self.readout == "softmax" and self.init == "loglinear" and chi >= C + 1:
            ll = LogLinear(False, Cs=(2.0,)).fit(X, y, Xv, yv, cards)
            off = OneHot(cards).off
            for k, d in enumerate(cards):
                self.A[k][0, :, 1:C + 1] += ll.W[off[k]:off[k] + d, :]
            self.W = np.zeros((chi, C))
            self.W[0] = ll.b
            self.W[1:C + 1] = np.eye(C)
            self.W[C + 1:] = 0.05 * rng.normal(size=(chi - C - 1, C))
            noise = 0.02
        else:
            self.W = rng.normal(size=(chi, C)) / np.sqrt(chi)
            noise = 0.15
        for k in range(self.N):
            self.A[k] = self.A[k] + noise * rng.normal(size=self.A[k].shape) / np.sqrt(chi)
        self.A0 = [a.copy() for a in self.A]
        best, bad, best_state, self.hist = self.loss(Dv), 0, self._state(), []
        self.hist.append((-1, self.loss(D), best, 0.0))
        for sweep in range(self.max_sweeps):
            ls = self._forward(D)
            # read-out: convex in W
            h = ls[-1]

            def fW(w):
                W = w.reshape(chi, C)
                loss, g = self._loss_grad_f(h @ W, D)
                return loss + 0.5 * self.lam * (W * W).sum(), (h.T @ g + self.lam * W).ravel()
            self.W = minimize(fW, self.W.ravel(), jac=True, method="L-BFGS-B", options={"maxiter": self.inner}).x.reshape(chi, C)
            R = np.broadcast_to(self.W, (D.m, chi, C)).copy()         # R_k(x): product of cores right of k, times W
            for k in range(self.N - 1, -1, -1):
                lk = ls[k]
                shape = self.A[k].shape
                grp = D.g[k]

                Ls = [lk[idx] for _, idx in grp]
                Rs = [R[idx] for _, idx in grp]

                def fA(a, shape=shape, grp=grp, k=k, Ls=Ls, Rs=Rs):
                    A = a.reshape(shape)
                    f = np.zeros((D.m, C))
                    for (v, idx), L_, R_ in zip(grp, Ls, Rs):
                        f[idx] = np.matmul((L_ @ A[:, v, :])[:, None, :], R_)[:, 0, :]
                    loss, g = self._loss_grad_f(f, D)
                    G = np.zeros(shape)
                    for (v, idx), L_, R_ in zip(grp, Ls, Rs):
                        G[:, v, :] = L_.T @ np.matmul(R_, g[idx][:, :, None])[:, :, 0]
                    dA = A - self.A0[k]
                    return loss + 0.5 * self.lam * (dA * dA).sum(), (G + self.lam * dA).ravel()
                self.A[k] = minimize(fA, self.A[k].ravel(), jac=True, method="L-BFGS-B",
                                     options={"maxiter": self.inner}).x.reshape(shape)
                if k > 0:                                              # absorb the solved core into R
                    Rn = np.zeros((D.m, self.A[k].shape[0], C))
                    for (v, idx), R_ in zip(grp, Rs):
                        Rn[idx] = np.matmul(self.A[k][:, v, :], R_)
                    R = Rn
                del Ls, Rs
            tr, va = self.loss(D), self.loss(Dv)
            self.hist.append((sweep, tr, va, time.time() - t0))
            if va < best - 1e-4:
                best, bad, best_state = va, 0, self._state()
            else:
                bad += 1
                if bad >= self.patience:
                    break
        self.A, self.W = best_state
        return self

    def _state(self):
        return [a.copy() for a in self.A], self.W.copy()

    def n_params(self):
        return sum(a.size for a in self.A) + self.W.size

    # -------------------------------------------------------------- inference
    def p(self, row):
        if self.order is not None:
            row = [row[i] for i in self.order]
        v = self.A[0][0, row[0], :]
        for k in range(1, self.N):
            v = v @ self.A[k][:, row[k], :]
        f = v @ self.W
        if self.readout == "softmax":
            return _softmax(f)
        f2 = f * f + 1e-300
        return f2 / f2.sum()


class TTN:
    """Tree tensor network with a softmax read-out: leaves embed each input, every internal node merges
    its two children with a 3-way tensor, the root feeds the read-out. The score is linear in each
    tensor, so training is the same alternating convex optimisation (top-down, one tensor at a time)."""

    def __init__(self, m=26, inner=6, max_sweeps=4, patience=1, lam=1e-4, seed=0, name=None):
        self.m, self.inner, self.max_sweeps, self.patience, self.lam, self.seed = m, inner, max_sweeps, patience, lam, seed
        self.readout = "softmax"
        self.name = name or f"ttn_m{m}"

    _loss_grad_f = TT._loss_grad_f

    def _u(self, node, D):
        if node < self.N:
            return self.E[node][D.U[:, node]]
        l, r = self.kids[node]
        ul, ur = self._u(l, D), self._u(r, D)
        return (ul[:, :, None] * ur[:, None, :]).reshape(D.m, -1) @ self.T[node].reshape(-1, self.m)

    def loss(self, D):
        return self._loss_grad_f(self._u(self.root, D) @ self.W, D)[0]

    def fit(self, X, y, Xv, yv, cards):
        t0 = time.time()
        m = self.m
        assert m >= C + 1
        self.cards, self.N = list(cards), len(cards)
        rng = np.random.default_rng(self.seed)
        D, Dv = Agg(X, y, cards), Agg(Xv, yv, cards)
        ll = LogLinear(False, Cs=(2.0,)).fit(X, y, Xv, yv, cards)
        off = OneHot(cards).off
        self.E = []
        for k, d in enumerate(cards):
            e = 0.02 * rng.normal(size=(d, m)) / np.sqrt(m)
            e[:, 0] += 1.0
            e[:, 1:C + 1] += ll.W[off[k]:off[k] + d, :]
            self.E.append(e)
        self.kids, self.T = {}, {}
        cur, nxt_id = list(range(self.N)), self.N
        while len(cur) > 1:
            nxt = []
            for i in range(0, len(cur) - 1, 2):
                t = 0.02 * rng.normal(size=(m, m, m)) / m
                t[0, 0, 0] += 1.0
                for j in range(1, m):
                    t[j, 0, j] += 1.0
                    t[0, j, j] += 1.0
                self.kids[nxt_id], self.T[nxt_id] = (cur[i], cur[i + 1]), t
                nxt.append(nxt_id)
                nxt_id += 1
            if len(cur) % 2:
                nxt.append(cur[-1])
            cur = nxt
        self.root = cur[0]
        self.W = np.zeros((m, C))
        self.W[0] = ll.b
        self.W[1:C + 1] = np.eye(C)
        self.W[C + 1:] = 0.05 * rng.normal(size=(m - C - 1, C))
        self.E0 = [e.copy() for e in self.E]
        self.T0 = {k: v.copy() for k, v in self.T.items()}
        best, bad, best_state, self.hist = self.loss(Dv), 0, self._state(), [(-1, self.loss(D), self.loss(Dv), 0.0)]

        def lbfgs(fun, x0):
            return minimize(fun, x0.ravel(), jac=True, method="L-BFGS-B", options={"maxiter": self.inner}).x.reshape(x0.shape)

        def solve(node, Env):
            if node < self.N:
                grp = D.g[node]
                Es = [Env[idx] for _, idx in grp]

                def fE(e):
                    E_ = e.reshape(self.E[node].shape)
                    f = np.zeros((D.m, C))
                    for (v, idx), En in zip(grp, Es):
                        f[idx] = E_[v] @ En
                    loss, g = self._loss_grad_f(f, D)
                    G = np.zeros_like(E_)
                    for (v, idx), En in zip(grp, Es):
                        G[v] = np.matmul(En, g[idx][:, :, None])[:, :, 0].sum(0)
                    dE = E_ - self.E0[node]
                    return loss + 0.5 * self.lam * (dE * dE).sum(), (G + self.lam * dE).ravel()
                self.E[node] = lbfgs(fE, self.E[node])
                return
            l, r = self.kids[node]
            ul, ur = self._u(l, D), self._u(r, D)
            P = (ul[:, :, None] * ur[:, None, :]).reshape(D.m, -1)

            def fT(t):
                Tm = t.reshape(-1, m)
                f = np.matmul((P @ Tm)[:, None, :], Env)[:, 0, :]
                loss, g = self._loss_grad_f(f, D)
                G = P.T @ np.matmul(Env, g[:, :, None])[:, :, 0]
                dT = Tm - self.T0[node].reshape(-1, m)
                return loss + 0.5 * self.lam * (dT * dT).sum(), (G + self.lam * dT).ravel()
            self.T[node] = lbfgs(fT, self.T[node].reshape(-1, m)).reshape(m, m, m)
            del P
            T = self.T[node]
            EnvL = np.matmul(np.einsum("abp,nb->nap", T, ur), Env)
            solve(l, EnvL)
            del EnvL
            ul = self._u(l, D)
            EnvR = np.matmul(np.einsum("abp,na->nbp", T, ul), Env)
            solve(r, EnvR)

        for sweep in range(self.max_sweeps):
            h = self._u(self.root, D)

            def fW(w):
                W = w.reshape(m, C)
                loss, g = self._loss_grad_f(h @ W, D)
                return loss + 0.5 * self.lam * (W * W).sum(), (h.T @ g + self.lam * W).ravel()
            self.W = lbfgs(fW, self.W)
            solve(self.root, np.broadcast_to(self.W, (D.m, m, C)))
            tr, va = self.loss(D), self.loss(Dv)
            self.hist.append((sweep, tr, va, time.time() - t0))
            if va < best - 1e-4:
                best, bad, best_state = va, 0, self._state()
            else:
                bad += 1
                if bad >= self.patience:
                    break
        self.E, self.T, self.W = best_state
        return self

    def _state(self):
        return [e.copy() for e in self.E], {k: v.copy() for k, v in self.T.items()}, self.W.copy()

    def n_params(self):
        return sum(e.size for e in self.E) + sum(t.size for t in self.T.values()) + self.W.size

    def _vec(self, node, row):
        if node < self.N:
            return self.E[node][row[node]]
        l, r = self.kids[node]
        return np.outer(self._vec(l, row), self._vec(r, row)).ravel() @ self.T[node].reshape(-1, self.m)

    def p(self, row):
        return _softmax(self._vec(self.root, row) @ self.W)


def make(name):
    """tt:<chi>[:born][:rand][:lam=..][:rev]  e.g. tt:32, tt:48, tt:32:born"""
    parts = name.split(":")
    chi = int(parts[1]) if len(parts) > 1 else 32
    kw = dict(chi=chi, name=name)
    for p in parts[2:]:
        if p == "born":
            kw["readout"] = "born"
        elif p == "rand":
            kw["init"] = "rand"
        elif p.startswith("lam="):
            kw["lam"] = float(p[4:])
        elif p.startswith("inner="):
            kw["inner"] = int(p[6:])
        elif p.startswith("sweeps="):
            kw["max_sweeps"] = int(p[7:])
    return TT(**kw)
