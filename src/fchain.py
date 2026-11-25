"""Factored Born chain (tensor-network proposer, revision 2).

Same idea as chain.py (amplitudes, Born rule, isometric read-out, exact normalisation), but every
big tensor is factored so that evidence combines multiplicatively per memory coordinate:

    b      = prod_k g_k[f_k]                 (elementwise; CP form over the feature sites)
    v_0    = b / |b| @ O_0                   (orthogonal rotation of the chi-dim memory)
    p(t_j = s | v_j) = sum_i v_ji^2 W_j[s,i]^2 / |v_j|^2      (Born rule; columns of W_j have unit norm)
    v_j+1  = (v_j * W_j[t_j]) @ O_j+1        (token acts as a diagonal gate, then a rotation)

The final memory state is traced out, so p(t|f) = |v_L|^2 is exactly normalised for every f.
With signs allowed in g, W and O, amplitudes interfere inside the rotations.

Training: local sweeps, one factor at a time (line search for g, Riemannian steps with retraction
for the unit-norm columns of W and the orthogonal O). No simultaneous end-to-end update.
"""
import time
import numpy as np
import scipy.sparse as sp

TINY = 1e-300


def _polar(M):
    u, _, vt = np.linalg.svd(M, full_matrices=False)
    return u @ vt


class FChain:
    name = "born_tn_factored"

    def __init__(self, feat_card, V, L, chi, seed=0):
        self.feat_card, self.V, self.L, self.chi = list(feat_card), V, L, chi
        self.K = len(feat_card)
        rng = np.random.default_rng(seed)
        self.g = [rng.normal(size=(d, chi)) if k == 0 else 1.0 + 0.3 * rng.normal(size=(d, chi))
                  for k, d in enumerate(feat_card)]
        self.O = [_polar(np.eye(chi) + 0.3 * rng.normal(size=(chi, chi)) / np.sqrt(chi)) for _ in range(L)]
        self.W = []
        for _ in range(L):
            w = rng.normal(size=(V, chi))
            self.W.append(w / np.linalg.norm(w, axis=0, keepdims=True))
        self._W2 = None

    def n_params(self):
        return sum(x.size for x in self.g) + sum(x.size for x in self.O) + sum(x.size for x in self.W)

    def state(self):
        return ([x.copy() for x in self.g], [x.copy() for x in self.O], [x.copy() for x in self.W])

    def load(self, st):
        self.g, self.O, self.W = [x.copy() for x in st[0]], [x.copy() for x in st[1]], [x.copy() for x in st[2]]
        self._W2 = None

    # ------------------------------------------------------------------ batch helpers
    @staticmethod
    def index(B):
        """Add sparse indicator matrices used for scatter-adds (cached on the Batch)."""
        if not hasattr(B, "SF"):
            B.SF = [sp.csr_matrix((np.ones(B.ncfg), (B.cfg[:, k], np.arange(B.ncfg)))) for k in range(B.cfg.shape[1])]
            B.ST = [sp.csr_matrix((np.ones(B.n), (B.T[:, j], np.arange(B.n))), shape=(B.T.max() + 1, B.n))
                    for j in range(B.T.shape[1])]
        return B

    def _enc(self, B):
        facs = [self.g[k][B.cfg[:, k]] for k in range(self.K)]
        b = facs[0].copy()
        for f in facs[1:]:
            b *= f
        nb = np.sqrt((b * b).sum(1)) + TINY
        return facs, b, nb, b / nb[:, None]

    def _dec(self, v, B, start=0):
        """Forward from the state entering position `start`. Returns (vs, us) lists and p."""
        vs, us = [v], []
        for j in range(start, self.L):
            u = v * self.W[j][B.T[:, j]]
            us.append(u)
            if j + 1 < self.L:
                v = u @ self.O[j + 1]
                vs.append(v)
        return vs, us

    def _ll(self, u_last):
        return np.log((u_last * u_last).sum(1) + TINY)

    def nll(self, B):
        _, _, _, bh = self._enc(B)
        _, us = self._dec((bh @ self.O[0])[B.cidx], B)
        return -self._ll(us[-1]).mean()

    def _back(self, vs, us, B, start=0):
        """Backward from the end to position `start`. Returns dict of gradients for W_j, O_j (j>start)
        and d(loglik)/d v_start (per sample)."""
        u = us[-1]
        du = 2.0 * u / ((u * u).sum(1) + TINY)[:, None] / B.n
        GW, GO = {}, {}
        for j in range(self.L - 1, start - 1, -1):
            v = vs[j - start]
            GW[j] = B.ST[j] @ (du * v)
            if GW[j].shape[0] < self.V:
                GW[j] = np.vstack([GW[j], np.zeros((self.V - GW[j].shape[0], self.chi))])
            dv = du * self.W[j][B.T[:, j]]
            if j > start:
                GO[j] = us[j - 1 - start].T @ dv
                du = dv @ self.O[j].T
        return GW, GO, dv

    def grads(self, B):
        """Full ambient gradient of the mean log-likelihood (used for checks only)."""
        self.index(B)
        facs, b, nb, bh = self._enc(B)
        vs, us = self._dec((bh @ self.O[0])[B.cidx], B)
        GW, GO, dv = self._back(vs, us, B)
        dv0 = B.S @ dv
        GO[0] = bh.T @ dv0
        Gg = self._enc_grads(facs, b, nb, bh, dv0 @ self.O[0].T, B)
        return -self._ll(us[-1]).mean(), Gg, [GO[j] for j in range(self.L)], [GW[j] for j in range(self.L)]

    def _enc_grads(self, facs, b, nb, bh, dbh, B, only=None):
        db = (dbh - bh * (bh * dbh).sum(1, keepdims=True)) / nb[:, None]
        pre = [np.ones_like(b)]
        for f in facs[:-1]:
            pre.append(pre[-1] * f)
        suf = [np.ones_like(b)]
        for f in facs[:0:-1]:
            suf.append(suf[-1] * f)
        suf = suf[::-1]
        out = {}
        for k in (range(self.K) if only is None else [only]):
            out[k] = B.SF[k] @ (db * pre[k] * suf[k])
            if out[k].shape[0] < self.g[k].shape[0]:
                out[k] = np.vstack([out[k], np.zeros((self.g[k].shape[0] - out[k].shape[0], self.chi))])
        return out if only is not None else [out[k] for k in range(self.K)]

    # ------------------------------------------------------------------ sweep training
    def fit_sweeps(self, B, Bval=None, max_sweeps=80, patience=6, verbose=False, time_limit=None):
        self.index(B)
        t0 = time.time()
        eta = {}
        best, best_state, bad, hist = np.inf, None, 0, []

        def try_step(key, apply, obj):
            """Backtracking: apply(eta) installs a candidate and returns its objective."""
            e = eta.get(key, 0.1)
            for _ in range(5):
                if apply(e) > obj + 1e-10:
                    eta[key] = min(e * 1.5, 1.0)
                    return True
                e *= 0.5
            eta[key] = e
            return False

        for sweep in range(max_sweeps):
            # ---------- feature factors g_k, one at a time ----------
            for k in range(self.K):
                facs, b, nb, bh = self._enc(B)
                vs, us = self._dec((bh @ self.O[0])[B.cidx], B)
                obj = self._ll(us[-1]).mean()
                _, _, dv = self._back(vs, us, B)
                G = self._enc_grads(facs, b, nb, bh, (B.S @ dv) @ self.O[0].T, B, only=k)[k]
                gn = np.linalg.norm(G)
                if gn < 1e-14:
                    continue
                old = self.g[k]
                scale = np.linalg.norm(old) / gn

                def apply(e, old=old, G=G, scale=scale, k=k):
                    self.g[k] = old + e * scale * G
                    return -self.nll(B)
                if not try_step(("g", k), apply, obj):
                    self.g[k] = old
            # ---------- decoder: O_0, W_0, O_1, W_1, ... one at a time ----------
            _, _, _, bh = self._enc(B)
            v = None
            for j in range(self.L):
                # --- rotation O_j ---
                src = bh if j == 0 else u_prev                 # rows that O_j acts on

                def fwd_from_O(Oj, j=j, src=src):
                    vj = (src @ Oj)[B.cidx] if j == 0 else src @ Oj
                    return vj, self._dec(vj, B, start=j)
                vj, (vs, us) = fwd_from_O(self.O[j])
                obj = self._ll(us[-1]).mean()
                GW, GO, dv = self._back(vs, us, B, start=j)
                G = (bh.T @ (B.S @ dv)) if j == 0 else (src.T @ dv)
                Oj = self.O[j]
                xi = 0.5 * (G - Oj @ G.T @ Oj)                  # tangent of the orthogonal group
                xn = np.linalg.norm(xi)
                if xn > 1e-14:
                    scale = np.sqrt(self.chi) / xn

                    def apply(e, Oj=Oj, xi=xi, scale=scale, j=j):
                        self.O[j] = _polar(Oj + e * scale * xi)
                        return self._ll(fwd_from_O(self.O[j])[1][1][-1]).mean()
                    if not try_step(("O", j), apply, obj):
                        self.O[j] = Oj
                vj, (vs, us) = fwd_from_O(self.O[j])
                # --- emission amplitudes W_j ---
                obj = self._ll(us[-1]).mean()
                GW, _, _ = self._back(vs, us, B, start=j)
                Wj = self.W[j]
                xi = GW[j] - Wj * (GW[j] * Wj).sum(0, keepdims=True)   # tangent of unit-norm columns
                xn = np.linalg.norm(xi)
                if xn > 1e-14:
                    scale = np.sqrt(self.chi) / xn

                    def apply(e, Wj=Wj, xi=xi, scale=scale, j=j, vj=vj):
                        w = Wj + e * scale * xi
                        self.W[j] = w / np.linalg.norm(w, axis=0, keepdims=True)
                        return self._ll(self._dec(vj, B, start=j)[1][-1]).mean()
                    if not try_step(("W", j), apply, obj):
                        self.W[j] = Wj
                u_prev = vj * self.W[j][B.T[:, j]]
            # ---------- monitoring / early stopping ----------
            tr = self.nll(B)
            va = self.nll(Bval) if Bval is not None else tr
            hist.append((sweep, tr, va, time.time() - t0))
            if verbose:
                print(f"  sweep {sweep:3d}  train {tr:.4f}  val {va:.4f}  t={time.time()-t0:.0f}s", flush=True)
            if va < best - 1e-4:
                best, bad, best_state = va, 0, self.state()
            else:
                bad += 1
                if bad >= patience:
                    break
            if time_limit and time.time() - t0 > time_limit:
                break
        if best_state is not None:
            self.load(best_state)
        self._W2 = None
        return hist

    # ------------------------------------------------------------------ search-time interface
    def root(self, feat):
        b = self.g[0][feat[0]].copy()
        for k in range(1, self.K):
            b *= self.g[k][feat[k]]
        if self._W2 is None:
            self._W2 = [w * w for w in self.W]
        return (b / (np.sqrt(b @ b) + TINY)) @ self.O[0]

    def probs(self, v, depth):
        v2 = v * v
        return (self._W2[depth] @ v2) / (v2.sum() + TINY), v

    def child(self, v, depth, s):
        u = v * self.W[depth][s]
        return u @ self.O[depth + 1] if depth + 1 < self.L else u

    def seq_logp(self, feat, toks):
        st, lp = self.root(feat), 0.0
        for j, t in enumerate(toks):
            p, aux = self.probs(st, j)
            lp += np.log(p[t] + TINY)
            st = self.child(aux, j, t)
        return lp
