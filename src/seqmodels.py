"""Sequence models over programs (study 14): the models of the quantum-inspired language-model proposal
(MMLM-QI-001), applied to programs instead of text.

Symbols: the language's primitives 0..V-1 and END = V (S = V + 1 symbols). A program is scored with its
END symbol; at the maximum length END is certain and is not scored (the same for every model).

Every model has a numpy inference interface:
    st = m.start(); p = m.dist(st) (probabilities over S symbols, summing to 1); st = m.step(st, sym)
and m.logprob(seq), m.sample(rng, maxlen), m.n_params. Gradient-trained models are fitted with JAX.

  Unigram          symbol frequencies (add-one)
  KN(n)            interpolated Kneser-Ney n-gram, absolute discount 0.75
  HMM(K)           hidden Markov model (a non-negative weighted automaton), softmax parameters, Adam
  SpectralWFA(r)   weighted automaton learned by the spectral method (Hankel matrix of prefix
                   probabilities, rank-r SVD); next-symbol probabilities clipped at 1e-6 and renormalised
  Kraus(D, complex, r)  quantum-inspired model: state rho (D x D), r Kraus operators per symbol with
                   sum_s,j K^dagger K = I; P(s | rho) = sum_j Tr(K rho K^dagger); rho <- sum_j K rho K^dagger / P.
                   r = 1 is the pure-state model (psi <- K psi / |K psi|). The constraint is kept exactly,
                   either by a QR parametrisation (the proposal's construction) trained with Adam, or by
                   Cayley-retraction gradient descent on the Stiefel manifold (Adhikary et al. 2020).
  GRU(H)           small recurrent neural network, the neural reference
"""
import math
from collections import Counter, defaultdict

import numpy as np


class Base:
    S = None

    def logprob(self, seq, maxlen):
        st, lp = self.start(), 0.0
        for t, s in enumerate(list(seq) + [self.S - 1]):
            if t == maxlen:                                   # END is certain at the maximum length
                break
            lp += math.log(max(self.dist(st)[s], 1e-300))
            if s != self.S - 1:
                st = self.step(st, s)
        return lp

    def sample(self, rng, maxlen):
        st, out = self.start(), []
        while len(out) < maxlen:
            p = self.dist(st)
            s = int(rng.choice(self.S, p=p))
            if s == self.S - 1:
                break
            out.append(s)
            st = self.step(st, s)
        return out


# ------------------------------------------------------------------------------------------------ classical
class Unigram(Base):
    def __init__(self, S):
        self.S = S

    def fit(self, tr, va=None, **kw):
        c = Counter(s for q in tr for s in list(q) + [self.S - 1])
        self.p = np.array([c.get(s, 0) + 1.0 for s in range(self.S)])
        self.p /= self.p.sum()
        self.n_params = self.S
        return self

    def start(self):
        return None

    def step(self, st, s):
        return None

    def dist(self, st):
        return self.p


class KN(Base):
    """Interpolated Kneser-Ney with beginning-of-sequence padding."""

    def __init__(self, S, n=3, d=0.75):
        self.S, self.n, self.d = S, n, d

    def fit(self, tr, va=None, **kw):
        BOS, n = -1, self.n
        self.c = [defaultdict(Counter) for _ in range(n)]       # c[k][history of length k][w]
        for q in tr:
            x = [BOS] * (n - 1) + list(q) + [self.S - 1]
            for i in range(n - 1, len(x)):
                for k in range(n):
                    self.c[k][tuple(x[i - k:i])][x[i]] += 1
        # continuation counts for lower orders: number of distinct left extensions
        self.cc = [defaultdict(Counter) for _ in range(n)]
        for k in range(1, n):
            for h, ws in self.c[k].items():
                for w in ws:
                    self.cc[k - 1][h[1:]][w] += 1
        self.n_params = sum(len(ws) for k in range(n) for ws in self.c[k].values())
        self.cache = {}
        return self

    def _p(self, h, k, top):
        """P(. | last k symbols of h) as a vector."""
        tab = (self.c if top else self.cc)[k]
        hk = tuple(h[len(h) - k:]) if k else ()
        lower = self._p(h, k - 1, False) if k > 0 else np.full(self.S, 1.0 / self.S)
        ws = tab.get(hk)
        if not ws:
            return lower
        tot = sum(ws.values())
        p = np.zeros(self.S)
        for w, c in ws.items():
            p[w] = max(c - self.d, 0) / tot
        return p + self.d * len(ws) / tot * lower

    def start(self):
        return (-1,) * (self.n - 1)

    def step(self, st, s):
        return (st + (s,))[1:] if self.n > 1 else st

    def dist(self, st):
        if st not in self.cache:
            self.cache[st] = self._p(st, self.n - 1, True)
        return self.cache[st]


class SpectralWFA(Base):
    """Spectral learning of a weighted automaton for prefix probabilities F(u) = P(program starts with u);
    P(s | u) = F(us) / F(u), P(END | u) = 1 - sum_s P(s | u)."""

    def __init__(self, S, r=8, min_count=2, basis_len=3):
        self.S, self.r, self.mc, self.basis_len = S, r, min_count, basis_len

    def fit(self, tr, va=None, **kw):
        V, N, B = self.S - 1, len(tr), self.basis_len
        F = Counter()
        for q in tr:
            for k in range(len(q) + 1):
                F[tuple(q[:k])] += 1.0 / N
        sub = Counter(tuple(q[i:j]) for q in tr for i in range(len(q) + 1) for j in range(i, min(len(q), i + B) + 1))
        pre = sorted((u for u, c in F.items() if len(u) <= B and c * N >= self.mc), key=len)
        suf = sorted((v for v, c in sub.items() if c >= self.mc), key=len)
        pi, si = {u: i for i, u in enumerate(pre)}, {v: i for i, v in enumerate(suf)}
        H = np.zeros((len(pre), len(suf)))
        Hs = np.zeros((V, len(pre), len(suf)))
        for w, f in F.items():                                 # H[u, v] = F(uv), H_s[u, v] = F(u s v)
            for k in range(len(w) + 1):
                if w[:k] in pi and w[k:] in si:
                    H[pi[w[:k]], si[w[k:]]] = f
                if k < len(w) and w[:k] in pi and w[k + 1:] in si:
                    Hs[w[k], pi[w[:k]], si[w[k + 1:]]] = f
        U, sv, Vt = np.linalg.svd(H, full_matrices=False)
        r = min(self.r, int(np.sum(sv > 1e-12)))
        Vr = Vt[:r].T
        HVp = np.linalg.pinv(H @ Vr)
        self.a0 = H[pi[()], :] @ Vr                            # row of the empty prefix
        self.ainf = HVp @ H[:, si[()]]                         # column of the empty suffix
        self.A = np.stack([HVp @ Hs[s] @ Vr for s in range(V)])
        self.Aa = self.A @ self.ainf                           # (V, r): F(us) = st . Aa[s]
        self.n_params = 2 * r + V * r * r + self.S
        self.uni, self.lam = Unigram(self.S).fit(tr).p, 0.0
        if va:                                                 # mix with the unigram, weight chosen on validation data
            best = None
            for lam in (0.0, 0.01, 0.03, 0.1, 0.3):
                self.lam = lam
                ll = sum(self.logprob(q, 99) for q in va)
                if best is None or ll > best[0]:
                    best = (ll, lam)
            self.lam = best[1]
        return self

    def start(self):
        return self.a0

    def step(self, st, s):
        return st @ self.A[s]

    def dist(self, st):
        Fu = float(st @ self.ainf)
        nxt = self.Aa @ st
        p = np.append(nxt, Fu - nxt.sum()) / Fu if abs(Fu) > 1e-12 else np.full(self.S, 1.0)
        p = np.clip(p, 1e-6, None)
        return (1 - self.lam) * p / p.sum() + self.lam * self.uni


# ------------------------------------------------------------------------------------------- gradient-trained
def _pad(seqs, S):
    L = max(len(q) for q in seqs) + 1
    X = np.full((len(seqs), L), S - 1, dtype=np.int32)
    M = np.zeros((len(seqs), L), dtype=np.float32)
    for i, q in enumerate(seqs):
        X[i, :len(q)] = q
        M[i, :len(q) + 1] = 1
    return X, M


def _adam_fit(loss, params, tr, va, S, lr=0.02, steps=3000, every=25, patience=12, seed=0):
    import jax, jax.numpy as jnp
    Xt, Mt = map(jnp.asarray, _pad(tr, S))
    Xv, Mv = map(jnp.asarray, _pad(va, S))
    vg = jax.jit(jax.value_and_grad(lambda p: loss(p, Xt, Mt)))
    lv = jax.jit(lambda p: loss(p, Xv, Mv))
    m = jax.tree_util.tree_map(jnp.zeros_like, params)
    v = jax.tree_util.tree_map(jnp.zeros_like, params)
    best, bestp, bad, b1, b2 = np.inf, params, 0, 0.9, 0.999
    for t in range(1, steps + 1):
        _, g = vg(params)
        m = jax.tree_util.tree_map(lambda a, b: b1 * a + (1 - b1) * b, m, g)
        v = jax.tree_util.tree_map(lambda a, b: b2 * a + (1 - b2) * b * b, v, g)
        params = jax.tree_util.tree_map(lambda p, a, b: p - lr * (a / (1 - b1 ** t)) / (jnp.sqrt(b / (1 - b2 ** t)) + 1e-8), params, m, v)
        if t % every == 0:
            l = float(lv(params))
            if l < best - 1e-5:
                best, bestp, bad = l, params, 0
            else:
                bad += 1
                if bad >= patience:
                    break
    return jax.tree_util.tree_map(lambda a: np.asarray(a).astype(np.complex128 if np.iscomplexobj(a) else np.float64), bestp), best


class HMM(Base):
    def __init__(self, S, K=16, seed=0):
        self.S, self.K, self.seed = S, K, seed

    def fit(self, tr, va, **kw):
        import jax, jax.numpy as jnp
        K, S = self.K, self.S
        rng = np.random.default_rng(self.seed)
        p0 = {"pi": rng.normal(0, .1, K), "T": rng.normal(0, .1, (K, K)), "E": rng.normal(0, .1, (K, S))}

        def loss(p, X, M):
            pi, T, E = jax.nn.softmax(p["pi"]), jax.nn.softmax(p["T"], 1), jax.nn.softmax(p["E"], 1)

            def f(a, xm):
                x, m = xm
                ex = E[:, x].T                                   # (N, K); a: (N, K)
                px = jnp.sum(a * ex, 1)
                post = a * ex / px[:, None]
                return post @ T, jnp.log(px) * m
            _, lp = jax.lax.scan(f, jnp.tile(pi, (X.shape[0], 1)), (X.T, M.T))
            return -jnp.sum(lp) / X.shape[0]
        p, self.val = _adam_fit(loss, p0, tr, va, S, seed=self.seed)
        e = lambda z, ax=-1: np.exp(z - z.max(ax, keepdims=True)) / np.exp(z - z.max(ax, keepdims=True)).sum(ax, keepdims=True)
        self.pi, self.T, self.E = e(p["pi"]), e(p["T"], 1), e(p["E"], 1)
        self.n_params = K + K * K + K * S
        return self

    def start(self):
        return self.pi

    def step(self, a, s):
        post = a * self.E[:, s]
        return (post / post.sum()) @ self.T

    def dist(self, a):
        p = a @ self.E
        return p / p.sum()


class Kraus(Base):
    def __init__(self, S, D=8, complex_=True, r=1, method="qr", seed=0, lr=0.02, init="random", noise=0.01):
        self.S, self.D, self.cx, self.r, self.method, self.seed, self.lr = S, D, complex_, r, method, seed, lr
        self.init, self.noise = init, noise

    # -- the model, written for JAX (X: stacked operators (S*r*D, D) with orthonormal columns)
    def _loss(self, X, psi0, Xs, Ms):
        import jax, jax.numpy as jnp
        S, r, D = self.S, self.r, self.D
        K = X.reshape(S, r, D, D)
        psi0 = psi0 / jnp.linalg.norm(psi0)
        rho0 = jnp.outer(psi0, jnp.conj(psi0))

        def f(rho, xm):                                        # rho: (N, D, D)
            x, m = xm
            Kx = K[x]                                          # (N, r, D, D)
            new = jnp.einsum("nrij,njk,nrlk->nil", Kx, rho, jnp.conj(Kx))
            pr = jnp.real(jnp.einsum("nii->n", new))
            return new / jnp.maximum(pr, 1e-30)[:, None, None], jnp.log(jnp.maximum(pr, 1e-30)) * m
        _, lp = jax.lax.scan(f, jnp.tile(rho0, (Xs.shape[0], 1, 1)), (Xs.T, Ms.T))
        return -jnp.sum(lp) / Xs.shape[0]

    def fit(self, tr, va, **kw):
        import jax, jax.numpy as jnp
        S, r, D = self.S, self.r, self.D
        rng = np.random.default_rng(self.seed)
        n = S * r * D
        raw = rng.normal(0, 1, (n, D)) + (1j * rng.normal(0, 1, (n, D)) if self.cx else 0)
        psi = np.eye(D)[0] + 0j if self.cx else np.eye(D)[0]
        if self.init == "bigram":                  # exact smoothed bigram: state = previous primitive (0..V-1) or start (V)
            assert D == S and r == 1, "bigram start needs D = S and one operator per symbol"
            V = S - 1
            kn = KN(S, 2).fit(tr)
            Kb = np.zeros((S, D, D))
            for prev in range(D):
                p = kn.dist((prev if prev < V else -1,))
                for sym in range(S):               # |prev> -> sqrt(P(sym | prev)) |sym> (END goes to the start index V)
                    Kb[sym, sym if sym < V else V, prev] = np.sqrt(p[sym])
            raw = Kb.reshape(n, D) + self.noise * rng.normal(0, 1, (n, D))
            if self.cx:
                raw = raw + 1j * self.noise * rng.normal(0, 1, (n, D))
            psi = np.eye(D)[V] + (0j if self.cx else 0)
        if self.method == "qr":
            def unpack(p):
                Z = p["re"] + 1j * p["im"] if self.cx else p["re"]
                return jnp.linalg.qr(Z)[0], (p["pre"] + 1j * p["pim"] if self.cx else p["pre"])
            p0 = {"re": raw.real, "im": raw.imag if self.cx else np.zeros(1), "pre": psi.real, "pim": psi.imag if self.cx else np.zeros(1)}
            loss = lambda p, X_, M_: self._loss(*unpack(p), X_, M_)
            p, self.val = _adam_fit(loss, p0, tr, va, S, lr=self.lr, seed=self.seed)
            X, ps = unpack({k: jnp.asarray(v) for k, v in p.items()})
            X, ps = np.asarray(X), np.asarray(ps)
        else:                                                  # Cayley retraction on the Stiefel manifold
            X = np.linalg.qr(raw)[0]
            ps = psi
            Xt, Mt = map(jnp.asarray, _pad(tr, S))
            Xv, Mv = map(jnp.asarray, _pad(va, S))
            ps_j = jnp.asarray(ps)
            if self.cx:
                g = jax.jit(jax.grad(lambda a, b: self._loss(a + 1j * b, ps_j, Xt, Mt), argnums=(0, 1)))
            else:
                g = jax.jit(jax.grad(lambda a: self._loss(a, ps_j, Xt, Mt)))
            lv = jax.jit(lambda Z: self._loss(Z, ps_j, Xv, Mv))
            best, bestX, bad, tau = np.inf, X, 0, self.lr * 10
            for t in range(1, 1501):
                if self.cx:
                    ga, gb = g(jnp.asarray(X.real), jnp.asarray(X.imag))
                    G = np.asarray(ga) + 1j * np.asarray(gb)
                else:
                    G = np.asarray(g(jnp.asarray(X)))
                W = G @ X.conj().T - X @ G.conj().T            # skew-Hermitian
                I = np.eye(len(X))
                X = np.linalg.solve(I + tau / 2 * W, (I - tau / 2 * W) @ X)
                if t % 25 == 0:
                    l = float(lv(jnp.asarray(X)))
                    if l < best - 1e-5:
                        best, bestX, bad = l, X.copy(), 0
                    else:
                        bad += 1
                        if bad >= 12:
                            break
            X, self.val = bestX, best
        X = np.linalg.qr(np.asarray(X, dtype=np.complex128 if self.cx else np.float64))[0]   # exact in float64
        self.K = X.reshape(S, r, D, D)
        ps = np.asarray(ps, dtype=np.complex128 if self.cx else np.float64)
        ps = ps / np.linalg.norm(ps)
        self.rho0 = np.outer(ps, ps.conj())
        self.n_params = (2 if self.cx else 1) * (S * r * D * D + D)
        dev = np.abs(np.einsum("srji,srjk->ik", self.K.conj(), self.K) - np.eye(D)).max()
        assert dev < 1e-6, f"Kraus completeness violated: {dev}"   # sum_s,j K^dagger K = I
        return self

    def start(self):
        return self.rho0

    def step(self, rho, s):
        new = np.einsum("rij,jk,rlk->il", self.K[s], rho, self.K[s].conj())
        return new / np.real(np.trace(new))

    def dist(self, rho):
        p = np.real(np.einsum("srij,jk,srik->s", self.K, rho, self.K.conj()))
        p = np.clip(p, 0, None)
        return p / p.sum()


class GRU(Base):
    def __init__(self, S, H=32, E=16, seed=0):
        self.S, self.H, self.Ed, self.seed = S, H, E, seed

    def fit(self, tr, va, **kw):
        import jax, jax.numpy as jnp
        S, H, E = self.S, self.H, self.Ed
        rng = np.random.default_rng(self.seed)
        sc = lambda a, b: rng.normal(0, 1 / math.sqrt(a), (a, b))
        p0 = {"emb": rng.normal(0, .1, (S + 1, E)), "Wz": sc(E + H, H), "Wr": sc(E + H, H), "Wh": sc(E + H, H),
              "bz": np.zeros(H), "br": np.zeros(H), "bh": np.zeros(H), "Wo": sc(H, S), "bo": np.zeros(S)}
        self._cell = lambda p, h, x: self._gru(p, h, x, jnp)

        def loss(p, X, M):
            N = X.shape[0]
            inp = jnp.concatenate([jnp.full((N, 1), S), X[:, :-1]], 1)   # BOS then the symbols

            def f(h, xm):
                xi, y, m = xm
                h = self._gru(p, h, p["emb"][xi], jnp)
                lo = jax.nn.log_softmax(h @ p["Wo"] + p["bo"])
                return h, jnp.take_along_axis(lo, y[:, None], 1)[:, 0] * m
            _, lp = jax.lax.scan(f, jnp.zeros((N, H)), (inp.T, X.T, M.T))
            return -jnp.sum(lp) / N
        p, self.val = _adam_fit(loss, p0, tr, va, S, lr=0.01, seed=self.seed)
        self.p = p
        self.n_params = sum(int(np.prod(v.shape)) for v in p.values())
        return self

    @staticmethod
    def _gru(p, h, x, xp):
        sig = lambda z: 1 / (1 + xp.exp(-z))
        hx = xp.concatenate([x, h], -1)
        z, r = sig(hx @ p["Wz"] + p["bz"]), sig(hx @ p["Wr"] + p["br"])
        hh = xp.tanh(xp.concatenate([x, r * h], -1) @ p["Wh"] + p["bh"])
        return (1 - z) * h + z * hh

    def start(self):
        return self._gru(self.p, np.zeros(self.H), self.p["emb"][self.S], np)

    def step(self, h, s):
        return self._gru(self.p, h, self.p["emb"][s], np)

    def dist(self, h):
        z = h @ self.p["Wo"] + self.p["bo"]
        e = np.exp(z - z.max())
        return e / e.sum()


def make(name, S, seed=0):
    """'uni', 'kn3', 'hmm16', 'wfa8', 'kraus8c' (complex, QR), 'kraus8r' (real), 'kraus4c2' (two operators per
    symbol), 'kraus8cC' (Cayley retraction), 'kraus25rb' (started as an exact bigram), 'mps8' (DMRG-style sweeps, bond dimension at most 8), 'gru32'."""
    import re
    if name == "uni":
        return Unigram(S)
    m = re.fullmatch(r"kn(\d)", name)
    if m:
        return KN(S, int(m[1]))
    m = re.fullmatch(r"hmm(\d+)", name)
    if m:
        return HMM(S, int(m[1]), seed)
    m = re.fullmatch(r"wfa(\d+)", name)
    if m:
        return SpectralWFA(S, int(m[1]))
    m = re.fullmatch(r"kraus(\d+)([cr])(\d?)(C?)(b?)", name)
    if m:
        return Kraus(S, int(m[1]), m[2] == "c", int(m[3] or 1), "cayley" if m[4] else "qr", seed, init="bigram" if m[5] else "random")
    m = re.fullmatch(r"mps(\d+)", name)
    if m:
        return MPS(S, int(m[1]), seed=seed)
    m = re.fullmatch(r"gru(\d+)", name)
    if m:
        return GRU(S, int(m[1]), seed=seed)
    raise ValueError(name)


class MPS(Base):
    """Born machine on a matrix product state over N fixed positions (programs padded with END), trained as in
    Han et al. 2018 (Phys. Rev. X 8, 031012): sweeps that merge two neighbouring tensors, take a gradient step on
    the merged block (a normalised step: local, with no global backpropagation), and split it again by SVD, keeping
    at most chi singular values above a relative cutoff, so bond dimensions adjust themselves. Real tensors.
    Next-symbol probabilities are exact in right-canonical form: P(s | prefix) = |L A_k[s]|^2 / |L|^2."""

    def __init__(self, S, chi=8, N=8, lr=0.1, cutoff=1e-4, sweeps=80, seed=0, patience=6, init="product", noise=0.05):
        self.S, self.chi, self.N, self.lr, self.cutoff, self.max_sweeps, self.seed = S, chi, N, lr, cutoff, sweeps, seed
        self.patience, self.init, self.noise = patience, init, noise

    def _pad(self, seqs):
        X = np.full((len(seqs), self.N), self.S - 1, dtype=np.int64)
        for i, q in enumerate(seqs):
            X[i, :len(q)] = q
        return X

    def _right_canonical(self):
        A = self.A
        for i in range(self.N - 1, 0, -1):                     # A[i] = R Q (LQ via QR of the transpose)
            a, d, b = A[i].shape
            q, r = np.linalg.qr(A[i].reshape(a, d * b).T)
            A[i] = q.T.reshape(-1, d, b)
            A[i - 1] = np.einsum("xdy,yz->xdz", A[i - 1], r.T)
        A[0] /= np.linalg.norm(A[0])                           # Z = 1

    def _nll(self, X):
        L = np.ones((len(X), 1))
        for i in range(self.N):
            L = np.einsum("na,nab->nb", L, self.A[i].transpose(1, 0, 2)[X[:, i]])
        return -np.mean(np.log(np.maximum(L[:, 0] ** 2, 1e-300)))

    def fit(self, tr, va, **kw):
        S, N, rng = self.S, self.N, np.random.default_rng(self.seed)
        X, Xv = self._pad(tr), self._pad(va)
        n = len(X)
        dims = [1] + [min(self.chi, S ** min(i, N - i)) for i in range(1, N)] + [1]
        if self.init == "product":                            # start at the per-position symbol frequencies
            self.A = []
            for i in range(N):
                a = rng.normal(0, self.noise, (dims[i], S, dims[i + 1]))
                f = np.bincount(X[:, i], minlength=S) + 0.5
                a[0, :, 0] += np.sqrt(f / f.sum())
                self.A.append(a)
        else:
            self.A = [rng.normal(0, 1, (dims[i], S, dims[i + 1])) for i in range(N)]
        self._right_canonical()
        R = [None] * (N + 1)                                   # R[i]: (n, chi_i) = A[i][x_i] ... A[N-1][x_{N-1}]
        R[N] = np.ones((n, 1))
        for i in range(N - 1, -1, -1):
            R[i] = np.einsum("nab,nb->na", self.A[i].transpose(1, 0, 2)[X[:, i]], R[i + 1])
        Lv = [np.ones((n, 1))] + [None] * N                     # L[i]: (n, chi_i) = A[0][x_0] ... A[i-1][x_{i-1}]
        best, bestA, bad, self.sweeps_used = np.inf, None, 0, 0
        order = [(i, +1) for i in range(N - 1)] + [(i, -1) for i in range(N - 2, -1, -1)]
        for sw in range(self.max_sweeps):
            for i, dirn in order:
                B = np.einsum("adb,beg->adeg", self.A[i], self.A[i + 1])
                Lx, Rx = Lv[i], R[i + 2]
                psi = np.einsum("na,nag,ng->n", Lx, B[:, X[:, i], X[:, i + 1], :].transpose(1, 0, 2), Rx)
                psi = np.where(np.abs(psi) < 1e-12, 1e-12, psi)
                G = np.zeros_like(B)
                w = 1.0 / psi
                for s in np.unique(X[:, i]):                   # sum over samples of psi'(x) / psi(x)
                    ms = X[:, i] == s
                    for t in np.unique(X[ms, i + 1]):
                        m = ms & (X[:, i + 1] == t)
                        G[:, s, t, :] = (Lx[m] * w[m, None]).T @ Rx[m]
                Z = np.sum(B * B)
                g = 2 * B / Z - 2 * G / n
                B = B - self.lr * g / max(np.linalg.norm(g), 1e-12) * np.linalg.norm(B)   # normalised step
                a, _, _, g = B.shape
                U, sv, Vt = np.linalg.svd(B.reshape(a * S, S * g), full_matrices=False)
                k = max(1, min(self.chi, int(np.sum(sv / sv[0] > self.cutoff))))
                U, sv, Vt = U[:, :k], sv[:k] / np.linalg.norm(sv[:k]), Vt[:k]
                if dirn > 0:
                    self.A[i], self.A[i + 1] = U.reshape(a, S, k), (sv[:, None] * Vt).reshape(k, S, g)
                    Lv[i + 1] = np.einsum("na,nab->nb", Lv[i], self.A[i].transpose(1, 0, 2)[X[:, i]])
                else:
                    self.A[i], self.A[i + 1] = (U * sv).reshape(a, S, k), Vt.reshape(k, S, g)
                    R[i + 1] = np.einsum("nab,nb->na", self.A[i + 1].transpose(1, 0, 2)[X[:, i + 1]], R[i + 2])
            self.sweeps_used = sw + 1
            l = self._nll(Xv)
            if l < best - 1e-4:
                best, bestA, bad = l, [a.copy() for a in self.A], 0
            else:
                bad += 1
                if bad >= self.patience:
                    break
        self.A, self.val = bestA, best
        self._right_canonical()
        self.n_params = sum(a.size for a in self.A)
        return self

    def entropies(self):
        """Entanglement entropy (bits) across each cut 1|2 ... N-1|N, from the Schmidt values."""
        A, out = [a.copy() for a in self.A], []
        for i in range(self.N - 1):                            # left-canonicalise step by step
            a, d, b = A[i].shape
            U, sv, Vt = np.linalg.svd(A[i].reshape(a * d, b), full_matrices=False)
            p = sv ** 2 / np.sum(sv ** 2)
            out.append(float(-np.sum(p[p > 0] * np.log2(p[p > 0]))))
            A[i] = U.reshape(a, d, -1)
            A[i + 1] = np.einsum("xy,yz,zdw->xdw", np.diag(sv), Vt, A[i + 1])
        return out

    def start(self):
        return (0, np.ones(1))

    def step(self, st, s):
        k, L = st
        L = L @ self.A[k][:, s, :]
        return (k + 1, L / np.linalg.norm(L))

    def dist(self, st):
        k, L = st
        if k >= self.N:
            p = np.zeros(self.S)
            p[-1] = 1.0
            return p
        p = np.sum(np.einsum("a,asb->sb", L, self.A[k]) ** 2, 1)
        return p / p.sum()


class Ensemble(Base):
    """Combination of sequence models: mode 'geo' (geometric mean of next-symbol distributions) or 'avg'
    (average), renormalised. The state is the tuple of the members' states."""

    def __init__(self, members, mode="geo"):
        self.m, self.mode, self.S = members, mode, members[0].S
        self.n_params = sum(x.n_params for x in members)

    def start(self):
        return tuple(x.start() for x in self.m)

    def step(self, st, s):
        return tuple(x.step(a, s) for x, a in zip(self.m, st))

    def dist(self, st):
        ps = [x.dist(a) for x, a in zip(self.m, st)]
        q = np.exp(np.mean([np.log(np.maximum(p, 1e-300)) for p in ps], 0)) if self.mode == "geo" else np.mean(ps, 0)
        return q / q.sum()
