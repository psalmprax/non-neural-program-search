"""Conditional chain proposers p(program | features).

mode="born"   : Born machine in isometric MPS form (a classically simulated quantum
                sequential model). Feature values act as matrices on a chi-dim memory
                vector b; program tokens are read out through isometric tensors;
                p(t|f) = (b^T A1[t1] ... AL[tL])^2 / |b|^2  -- amplitudes may be negative.
mode="nonneg" : identical shapes, but all entries >= 0 and probabilities are linear
                (an input-output hidden Markov chain). The "no interference" ablation.

Training for the Born machine is by local sweeps: one tensor at a time, using its left
and right environments, with a line search (encoder) or a Riemannian step on the Stiefel
manifold (decoder). There is no simultaneous end-to-end update. A global Adam trainer is
provided only as a diagnostic and for the nonneg baseline.
"""
import numpy as np
import scipy.sparse as sp

TINY = 1e-150


def _apply(vec, tensor, groups, transpose=False):
    """vec (n,a) x tensor (a,d,b) selected per row by groups -> (n,b). transpose: (n,b)->(n,a)."""
    out = np.zeros((vec.shape[0], tensor.shape[0] if transpose else tensor.shape[2]))
    for s, idx in groups:
        m = tensor[:, s, :]
        out[idx] = vec[idx] @ (m.T if transpose else m)
    return out


def _groups(col, card):
    g = []
    for s in range(card):
        idx = np.nonzero(col == s)[0]
        if len(idx):
            g.append((s, idx))
    return g


class Batch:
    """Pre-indexed training data. Encoder work is done once per distinct feature config."""

    def __init__(self, F, T, feat_card, V):
        F = np.asarray(F, dtype=np.int64)
        T = np.asarray(T, dtype=np.int64)
        self.n = F.shape[0]
        self.cfg, self.cidx = np.unique(F, axis=0, return_inverse=True)
        self.cidx = self.cidx.ravel()
        self.ncfg = self.cfg.shape[0]
        self.cnt = np.bincount(self.cidx, minlength=self.ncfg).astype(float)
        self.S = sp.csr_matrix((np.ones(self.n), (self.cidx, np.arange(self.n))),
                               shape=(self.ncfg, self.n))
        self.genc = [_groups(self.cfg[:, k], d) for k, d in enumerate(feat_card)]
        self.gdec = [_groups(T[:, j], V) for j in range(T.shape[1])]
        self.T = T


class Chain:
    def __init__(self, feat_card, V, L, chi, mode="born", seed=0, encoder="mps"):
        assert mode in ("born", "nonneg") and encoder in ("mps", "cp")
        self.feat_card, self.V, self.L, self.chi, self.mode = list(feat_card), V, L, chi, mode
        self.encoder = encoder
        self.K = len(feat_card)
        rng = np.random.default_rng(seed)
        self.enc = []
        # encoder="cp": every feature value acts as a DIAGONAL matrix, so the memory vector is an
        # elementwise product of per-feature factors (CP / naive-Bayes form of the amplitude tensor).
        self.mask = [None] * self.K
        for k, d in enumerate(feat_card):
            if k == 0:
                A = rng.normal(size=(1, d, chi)) / np.sqrt(chi)
            elif encoder == "cp":
                A = np.stack([np.diag(1.0 + 0.3 * rng.normal(size=chi)) for _ in range(d)], axis=1)
                self.mask[k] = np.eye(chi)[:, None, :]
            else:
                A = np.stack([np.eye(chi) + 0.3 * rng.normal(size=(chi, chi)) / np.sqrt(chi)
                              for _ in range(d)], axis=1)
            if mode == "nonneg":
                A = np.abs(A) + (0.05 if encoder == "mps" or k == 0 else 0.0)
                if self.mask[k] is not None:
                    A = A * self.mask[k]
            self.enc.append(A)
        bonds = [chi] * L + [1]
        for j in range(L - 1, 0, -1):                      # isometry needs c_in <= V * c_out
            bonds[j] = min(bonds[j], V * bonds[j + 1])
        self.bonds = bonds
        self.dec = []
        for j in range(L):
            cin, cout = bonds[j], bonds[j + 1]
            if mode == "born":
                q, _ = np.linalg.qr(rng.normal(size=(V * cout, cin)))
                A = q.T.reshape(cin, V, cout)
            else:
                A = rng.random(size=(cin, V, cout)) + 0.5
                A /= A.sum(axis=(1, 2), keepdims=True)
            self.dec.append(A)
        self._flat = None

    def n_params(self):
        ne = sum(a.size if m is None else a.shape[0] * a.shape[1] for a, m in zip(self.enc, self.mask))
        return ne + sum(a.size for a in self.dec)

    # ------------------------------------------------------------------ contractions
    def _norm(self, b):
        if self.mode == "born":
            return np.sqrt((b * b).sum(1)) + TINY
        return b.sum(1) + TINY

    def _enc_forward(self, B, start=0, l_start=None):
        l = l_start if l_start is not None else np.ones((B.ncfg, 1))
        ls = [l]
        for k in range(start, self.K):
            l = _apply(l, self.enc[k], B.genc[k])
            ls.append(l)
        return ls

    def _dec_backward(self, B):
        r = [None] * (self.L + 1)
        r[self.L] = np.ones((B.n, 1))
        for j in range(self.L - 1, -1, -1):
            r[j] = _apply(r[j + 1], self.dec[j], B.gdec[j], transpose=True)
        return r

    def _amp(self, bh_cfg, D, B):
        """Per-sample amplitude (born) or probability (nonneg): bh[cfg(x)] . D_x"""
        return np.einsum("ij,ij->i", bh_cfg[B.cidx], D)

    def _logp(self, amp):
        if self.mode == "born":
            return np.log(amp * amp + TINY)
        return np.log(np.maximum(amp, TINY))

    def nll(self, B):
        """Mean negative log-likelihood (nats per program) of padded programs given features."""
        b = self._enc_forward(B)[-1]
        bh = b / self._norm(b)[:, None]
        D = self._dec_backward(B)[0]
        return -self._logp(self._amp(bh, D, B)).mean()

    def _safe(self, amp):
        return np.where(np.abs(amp) < 1e-12, np.where(amp < 0, -1e-12, 1e-12), amp)

    def _delta(self, bh, nb, D, amp, B):
        """d(sum log-lik)/d b per config, divided by n."""
        c = 2.0 if self.mode == "born" else 1.0
        g = B.S @ (D / self._safe(amp)[:, None])            # (ncfg, chi)
        if self.mode == "born":
            return c * (g - B.cnt[:, None] * bh) / nb[:, None] / B.n
        return c * (g - B.cnt[:, None]) / nb[:, None] / B.n

    def _enc_backward(self, delta, B, stop=0):
        e = {self.K: delta}
        for k in range(self.K - 1, stop - 1, -1):
            e[k] = _apply(e[k + 1], self.enc[k], B.genc[k], transpose=True)
        return e

    def grads(self, B):
        """Full gradient of the mean log-likelihood w.r.t. every tensor (diagnostic / Adam)."""
        ls = self._enc_forward(B)
        b = ls[-1]
        nb = self._norm(b)
        bh = b / nb[:, None]
        r = self._dec_backward(B)
        amp = self._amp(bh, r[0], B)
        e = self._enc_backward(self._delta(bh, nb, r[0], amp, B), B, stop=1)
        genc = []
        for k in range(self.K):
            G = np.zeros_like(self.enc[k])
            for s, idx in B.genc[k]:
                G[:, s, :] = ls[k][idx].T @ e[k + 1][idx]
            if self.mask[k] is not None:
                G *= self.mask[k]
            genc.append(G)
        c = 2.0 if self.mode == "born" else 1.0
        a = bh[B.cidx]
        inv = 1.0 / self._safe(amp)
        gdec = []
        for j in range(self.L):
            G = np.zeros_like(self.dec[j])
            for s, idx in B.gdec[j]:
                G[:, s, :] = (c / B.n) * (a[idx] * inv[idx, None]).T @ r[j + 1][idx]
            gdec.append(G)
            a = _apply(a, self.dec[j], B.gdec[j])
        return -self._logp(amp).mean(), genc, gdec

    # ------------------------------------------------------------------ sweep training (born)
    def fit_sweeps(self, B, Bval=None, max_sweeps=60, steps=2, patience=4, verbose=False,
                   time_limit=None):
        import time
        assert self.mode == "born"
        t0 = time.time()
        eta_e = [0.1] * self.K
        eta_d = [0.1] * self.L
        best, best_state, bad, hist = np.inf, None, 0, []
        for sweep in range(max_sweeps):
            # ---------------- encoder pass: one tensor at a time ----------------
            D = self._dec_backward(B)[0]
            order = range(self.K) if sweep % 2 == 0 else range(self.K - 1, -1, -1)
            ls = self._enc_forward(B)
            for k in order:
                lk = ls[k]
                for _ in range(steps):
                    tail = self._enc_forward(B, start=k, l_start=lk)
                    b = tail[-1]
                    nb = self._norm(b)
                    bh = b / nb[:, None]
                    amp = self._amp(bh, D, B)
                    obj = self._logp(amp).mean()
                    e = self._enc_backward(self._delta(bh, nb, D, amp, B), B, stop=k + 1)
                    G = np.zeros_like(self.enc[k])
                    for s, idx in B.genc[k]:
                        G[:, s, :] = lk[idx].T @ e[k + 1][idx]
                    if self.mask[k] is not None:
                        G *= self.mask[k]
                    gn = np.linalg.norm(G)
                    if gn < 1e-14:
                        break
                    old = self.enc[k]
                    scale = np.linalg.norm(old) / gn
                    ok = False
                    for _try in range(8):
                        self.enc[k] = old + eta_e[k] * scale * G
                        b2 = self._enc_forward(B, start=k, l_start=lk)[-1]
                        bh2 = b2 / self._norm(b2)[:, None]
                        if self._logp(self._amp(bh2, D, B)).mean() > obj + 1e-10:
                            ok = True
                            break
                        eta_e[k] *= 0.5
                    if ok:
                        eta_e[k] = min(eta_e[k] * 1.5, 1.0)
                        self.enc[k] = self.enc[k] / (np.linalg.norm(self.enc[k]) + TINY) * np.linalg.norm(old)
                    else:
                        self.enc[k] = old
                        break
                if sweep % 2 == 0:                          # keep left environments current
                    ls[k + 1] = _apply(lk, self.enc[k], B.genc[k])
            # ---------------- decoder pass: Riemannian steps on isometries ----------------
            b = self._enc_forward(B)[-1]
            bh = b / self._norm(b)[:, None]
            a = bh[B.cidx]
            r = self._dec_backward(B)
            for j in range(self.L):
                cin, _, cout = self.dec[j].shape
                rj = r[j + 1]

                def amp_of(Aj):
                    out = np.zeros(B.n)
                    for s, idx in B.gdec[j]:
                        out[idx] = np.einsum("ij,ij->i", a[idx] @ Aj[:, s, :], rj[idx])
                    return out
                for _ in range(steps):
                    amp = amp_of(self.dec[j])
                    obj = self._logp(amp).mean()
                    inv = 1.0 / self._safe(amp)
                    G = np.zeros_like(self.dec[j])
                    for s, idx in B.gdec[j]:
                        G[:, s, :] = (2.0 / B.n) * (a[idx] * inv[idx, None]).T @ rj[idx]
                    Q = self.dec[j].reshape(cin, -1)
                    Gm = G.reshape(cin, -1)
                    GQ = Gm @ Q.T
                    xi = Gm - 0.5 * (GQ + GQ.T) @ Q          # tangent projection
                    xn = np.linalg.norm(xi)
                    if xn < 1e-14:
                        break
                    scale = np.sqrt(cin) / xn
                    ok = False
                    for _try in range(8):
                        u, _s, vt = np.linalg.svd(Q + eta_d[j] * scale * xi, full_matrices=False)
                        cand = (u @ vt).reshape(cin, self.V, cout)   # polar retraction
                        if self._logp(amp_of(cand)).mean() > obj + 1e-10:
                            ok = True
                            break
                        eta_d[j] *= 0.5
                    if ok:
                        self.dec[j] = cand
                        eta_d[j] = min(eta_d[j] * 1.5, 1.0)
                    else:
                        break
                a = _apply(a, self.dec[j], B.gdec[j])
            # ---------------- monitoring / early stopping ----------------
            tr = self.nll(B)
            va = self.nll(Bval) if Bval is not None else tr
            hist.append((sweep, tr, va, time.time() - t0))
            if verbose:
                print(f"  sweep {sweep:3d}  train {tr:.4f}  val {va:.4f}  t={time.time()-t0:.0f}s", flush=True)
            if va < best - 1e-4:
                best, bad = va, 0
                best_state = ([x.copy() for x in self.enc], [x.copy() for x in self.dec])
            else:
                bad += 1
                if bad >= patience:
                    break
            if time_limit and time.time() - t0 > time_limit:
                break
        if best_state is not None:
            self.enc, self.dec = best_state
        self._flat = None
        return hist

    # ------------------------------------------------------------------ global Adam (diagnostic / nonneg)
    def fit_adam(self, B, Bval=None, max_iters=600, lr=0.02, patience=40, verbose=False,
                 eval_every=10, time_limit=None):
        import time
        t0 = time.time()
        if self.mode == "nonneg":
            params = [np.log(np.maximum(a, 1e-300)) if m is None else np.log(a + (1 - m)) for a, m in
                      zip(self.enc, self.mask)] + [np.log(a) for a in self.dec]
        else:
            params = [a.copy() for a in self.enc] + [a.copy() for a in self.dec]
        m = [np.zeros_like(p) for p in params]
        v = [np.zeros_like(p) for p in params]
        best, best_state, bad, hist = np.inf, None, 0, []
        for it in range(1, max_iters + 1):
            nll, genc, gdec = self.grads(B)
            g = []
            if self.mode == "nonneg":
                for k in range(self.K):
                    g.append(self.enc[k] * genc[k])
                for j in range(self.L):
                    A, G = self.dec[j], gdec[j]
                    g.append(A * (G - (A * G).sum(axis=(1, 2), keepdims=True)))
            else:
                g = list(genc)
                for j in range(self.L):                     # project onto the Stiefel tangent space
                    cin = self.dec[j].shape[0]
                    Q, Gm = self.dec[j].reshape(cin, -1), gdec[j].reshape(cin, -1)
                    GQ = Gm @ Q.T
                    g.append((Gm - 0.5 * (GQ + GQ.T) @ Q).reshape(self.dec[j].shape))
            for i, (p, gi) in enumerate(zip(params, g)):
                m[i] = 0.9 * m[i] + 0.1 * gi
                v[i] = 0.999 * v[i] + 0.001 * gi * gi
                p += lr * (m[i] / (1 - 0.9 ** it)) / (np.sqrt(v[i] / (1 - 0.999 ** it)) + 1e-8)
            if self.mode == "nonneg":
                for k in range(self.K):
                    params[k] -= params[k].max()            # scale is irrelevant; avoid overflow
                    self.enc[k] = np.exp(params[k])
                    if self.mask[k] is not None:
                        self.enc[k] = self.enc[k] * self.mask[k]
                for j in range(self.L):
                    z = params[self.K + j]
                    z -= z.max(axis=(1, 2), keepdims=True)
                    A = np.exp(z)
                    self.dec[j] = A / A.sum(axis=(1, 2), keepdims=True)
            else:
                for k in range(self.K):
                    self.enc[k] = params[k]
                for j in range(self.L):
                    cin, _, cout = self.dec[j].shape
                    u, _s, vt = np.linalg.svd(params[self.K + j].reshape(cin, -1), full_matrices=False)
                    self.dec[j] = (u @ vt).reshape(cin, self.V, cout)
                    params[self.K + j] = self.dec[j].copy()
            if it % eval_every == 0:
                va = self.nll(Bval) if Bval is not None else nll
                hist.append((it, nll, va, time.time() - t0))
                if verbose:
                    print(f"  it {it:4d}  train {nll:.4f}  val {va:.4f}  t={time.time()-t0:.0f}s", flush=True)
                if va < best - 1e-4:
                    best, bad = va, 0
                    best_state = ([x.copy() for x in self.enc], [x.copy() for x in self.dec])
                else:
                    bad += eval_every
                    if bad >= patience:
                        break
                if time_limit and time.time() - t0 > time_limit:
                    break
        if best_state is not None:
            self.enc, self.dec = best_state
        self._flat = None
        return hist

    # ------------------------------------------------------------------ search-time interface
    def root(self, feat):
        v = np.ones(1)
        for k, f in enumerate(feat):
            v = v @ self.enc[k][:, f, :]
        n = np.sqrt(v @ v) if self.mode == "born" else v.sum()
        if self._flat is None:
            self._flat = [d.reshape(d.shape[0], -1) for d in self.dec]
        return v / (n + TINY)

    def probs(self, state, depth):
        """Exact p(next token | features, prefix) for all V tokens, plus child states."""
        M = (state @ self._flat[depth]).reshape(self.V, -1)
        if self.mode == "born":
            p = (M * M).sum(1) / (state @ state + TINY)
        else:
            p = M.sum(1) / (state.sum() + TINY)
        return p, M

    def child(self, aux, depth, s):
        return aux[s]

    def seq_logp(self, feat, toks):
        """log p(padded program | features) by chaining exact conditionals (for checks)."""
        st, lp = self.root(feat), 0.0
        for j, t in enumerate(toks):
            p, M = self.probs(st, j)
            lp += np.log(p[t] + TINY)
            st = M[t]
        return lp
