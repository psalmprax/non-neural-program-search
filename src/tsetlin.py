"""A small Tsetlin machine guide (rules in propositional logic, no floating point in the learner).

Wraps tsetlin.c (compiled on first use with gcc). Integer features are turned into bits ("x == v" for
every value v, and "x <= v" thresholds for features with more than two values) for values seen in at
least 0.5% and at most 99.5% of training rows; then B bits are kept, taking each label's most
informative bits in turn (mutual information). One binary machine per label; the class sum (votes) is
turned into a probability by a logistic fit on validation data.
"""
import ctypes, os, subprocess, time

import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))
_SO = os.path.join(_HERE, "libtsetlin.so")       # not tsetlin.so: Python would import that instead of tsetlin.py


def _lib():
    src = os.path.join(_HERE, "tsetlin.c")
    if not os.path.exists(_SO) or os.path.getmtime(_SO) < os.path.getmtime(src):
        subprocess.run(["gcc", "-O3", "-march=native", "-shared", "-fPIC", "-std=gnu11", "-o", _SO, src, "-lm"], check=True)
    lib = ctypes.CDLL(_SO)
    P = np.ctypeslib.ndpointer
    lib.tm_seed.argtypes = [ctypes.c_uint64]
    lib.tm_epoch.argtypes = [ctypes.c_int, P(np.int32), P(np.uint64), P(np.uint8), P(np.uint8),
                             ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_double, ctypes.c_int,
                             P(np.int16), P(np.uint64), P(np.int32)]
    lib.tm_score.argtypes = [ctypes.c_int, P(np.uint64), ctypes.c_int, ctypes.c_int, ctypes.c_int, P(np.uint64), P(np.int32), P(np.int32)]
    return lib


def candidate_bits(X, lo=0.005, hi=0.995):
    """(column, kind, value) specs; kind 0: x == v, kind 1: x <= v."""
    n, specs = len(X), []
    for j in range(X.shape[1]):
        vals, cnt = np.unique(X[:, j], return_counts=True)
        share = cnt / n
        for v, sh in zip(vals, share):
            if lo <= sh <= hi:
                specs.append((j, 0, v))
        if len(vals) > 2:
            cum = np.cumsum(share)
            for v, c in zip(vals[:-1], cum[:-1]):
                if lo <= c <= hi:
                    specs.append((j, 1, v))
    return specs


def bits(X, specs):
    out = np.empty((len(X), len(specs)), dtype=np.uint8)
    for k, (j, kind, v) in enumerate(specs):
        out[:, k] = (X[:, j] == v) if kind == 0 else (X[:, j] <= v)
    return out


def mutual_info(Bt, Y):
    n = len(Bt)
    b1 = Bt.astype(np.float32)
    n11 = b1.T @ Y.astype(np.float32)                          # bits x labels
    nb = b1.sum(0)[:, None]
    ny = Y.sum(0)[None, :].astype(np.float32)
    cells = [n11, nb - n11, ny - n11, n - nb - ny + n11]
    marg = [(nb, ny), (nb, n - ny), (n - nb, ny), (n - nb, n - ny)]
    mi = np.zeros_like(n11)
    for c, (a, b) in zip(cells, marg):
        p = np.maximum(c, 0) / n
        with np.errstate(divide="ignore", invalid="ignore"):
            mi += np.where(p > 0, p * np.log(p * n * n / (a * b)), 0)
    return mi


def select(Bt, Y, B):
    """Round-robin over labels, each taking its next most informative bit, until B distinct bits."""
    order = np.argsort(-mutual_info(Bt, Y), axis=0)            # per label
    chosen, seen, r = [], set(), 0
    while len(chosen) < min(B, Bt.shape[1]):
        for l in range(Y.shape[1]):
            k = int(order[r, l])
            if k not in seen:
                seen.add(k)
                chosen.append(k)
                if len(chosen) >= B:
                    break
        r += 1
    return chosen


def pack(Bt):
    """Literals = bits then negations; returns (packed uint64 [n][W], literal values uint8 [n][M])."""
    lv = np.concatenate([Bt, 1 - Bt], axis=1).astype(np.uint8)
    n, M = lv.shape
    W = (M + 63) // 64
    pad = np.zeros((n, W * 64), dtype=np.uint8)
    pad[:, :M] = lv
    x = np.packbits(pad, axis=1, bitorder="little").view("<u8").astype(np.uint64)   # bit k of word w = literal 64w+k
    return np.ascontiguousarray(x), np.ascontiguousarray(lv), M, W


def _logit_fit(v, y, iters=50):
    """Logistic regression of y on the class sum v (two parameters, Newton's method)."""
    a, b = 0.1, 0.0
    for _ in range(iters):
        p = 1 / (1 + np.exp(-(a * v + b)))
        g = np.array([np.sum((p - y) * v), np.sum(p - y)])
        w = p * (1 - p) + 1e-9
        H = np.array([[np.sum(w * v * v), np.sum(w * v)], [np.sum(w * v), np.sum(w)]]) + 1e-6 * np.eye(2)
        step = np.linalg.solve(H, g)
        a, b = a - step[0], b - step[1]
    return a, b


class TsetlinGuide:
    def __init__(self, B=1024, C=200, T=30, s=6.0, N=128, max_epochs=15, patience=3, seed=0):
        assert 1 <= C <= 4096 and T > 0 and s > 1.0, "Tsetlin machine: 1-4096 clauses, threshold T > 0, specificity s > 1"
        self.B, self.C, self.T, self.s, self.N = B, C, T, s, N
        self.max_epochs, self.patience, self.seed = max_epochs, patience, seed

    def fit(self, Xtr, Ytr, Xva, Yva, log=None):
        t0 = time.time()
        lib = _lib()
        lib.tm_seed(1000003 * (self.seed + 1))
        specs = candidate_bits(Xtr)
        Btr = bits(Xtr, specs)
        keep = select(Btr, Ytr, self.B)
        self.specs = [specs[k] for k in keep]
        xtr, lvtr, M, W = pack(Btr[:, keep])
        xva, _, _, _ = pack(bits(Xva, self.specs))
        L, C, N = Ytr.shape[1], self.C, self.N
        self.L, self.M, self.W = L, M, W
        st = np.full((L, C, M), N, dtype=np.int16)              # all literals start just excluded
        st[:, :, :] = np.where(np.random.default_rng(self.seed).random((L, C, M)) < 0.5, N, N + 1)
        inc = np.zeros((L, C, W), dtype=np.uint64)
        bitsel = (st > N)
        for k in range(M):                                      # build the include masks from the states
            w, b = divmod(k, 64)
            inc[:, :, w] |= bitsel[:, :, k].astype(np.uint64) << np.uint64(b)
        ninc = bitsel.sum(2).astype(np.int32)
        ytr = np.ascontiguousarray(Ytr.astype(np.uint8))
        rng = np.random.default_rng(self.seed)
        best, bad, self.hist = np.inf, 0, []
        for ep in range(self.max_epochs):
            order = rng.permutation(len(Xtr)).astype(np.int32)
            lib.tm_epoch(len(Xtr), order, xtr, lvtr, ytr, L, C, M, W, self.T, self.s, N, st, inc, ninc)
            v = self._votes(lib, xva, inc, ninc)
            cal = [_logit_fit(v[:, l].astype(np.float64), Yva[:, l]) for l in range(L)]
            p = np.clip(np.stack([1 / (1 + np.exp(-(a * v[:, l] + b))) for l, (a, b) in enumerate(cal)], 1), 1e-6, 1 - 1e-6)
            ll = float(-np.mean(Yva * np.log(p) + (1 - Yva) * np.log(1 - p)))
            self.hist.append((ep, ll, float(ninc.mean()), time.time() - t0))
            if log:
                log(f"#   tm epoch {ep}: val log-loss {ll:.4f}, mean literals per clause {ninc.mean():.1f}, {time.time()-t0:.0f}s")
            if ll < best - 1e-4:
                best, bad = ll, 0
                self.inc, self.ninc, self.cal = inc.copy(), ninc.copy(), cal
            else:
                bad += 1
                if bad >= self.patience:
                    break
        self.lib = lib
        return self

    def _votes(self, lib, x, inc, ninc):
        out = np.zeros((len(x), self.L), dtype=np.int32)
        lib.tm_score(len(x), x, self.L, self.C, self.W, inc, ninc, out)
        return out

    def predict(self, X):
        x, _, _, _ = pack(bits(X, self.specs))
        v = self._votes(self.lib, x, self.inc, self.ninc)
        return np.stack([1 / (1 + np.exp(-(a * v[:, l] + b))) for l, (a, b) in enumerate(self.cal)], 1)

    def rules(self, label, names=None, top=5):
        """Readable clauses for one label: lists of literals such as 'f12 == 3' or 'not f40 <= 1'."""
        out = []
        for c in range(self.C):
            lits = [k for k in range(self.M) if (int(self.inc[label, c, k // 64]) >> (k % 64)) & 1]
            if not lits:
                continue
            txt = []
            for k in lits:
                j, kind, v = self.specs[k % (self.M // 2)]
                nm = names[j] if names else f"f{j}"
                t = f"{nm} {'==' if kind == 0 else '<='} {v:g}"
                txt.append(t if k < self.M // 2 else "not " + t)
            out.append(("+" if c % 2 == 0 else "-", txt))
        return out[:top]


class PerLabelTsetlin:
    """One machine per label, each on its own K most informative bits (mutual information with that
    label), trained and stopped early label by label. Same automata and feedback as TsetlinGuide."""

    def __init__(self, K=128, C=200, T=30, s=6.0, N=128, max_epochs=15, patience=3, seed=0):
        assert 1 <= C <= 4096 and T > 0 and s > 1.0, "Tsetlin machine: 1-4096 clauses, threshold T > 0, specificity s > 1"
        self.K, self.C, self.T, self.s, self.N = K, C, T, s, N
        self.max_epochs, self.patience, self.seed = max_epochs, patience, seed

    def fit(self, Xtr, Ytr, Xva, Yva, log=None):
        t0 = time.time()
        lib = self.lib = _lib()
        lib.tm_seed(1000003 * (self.seed + 1))
        specs = candidate_bits(Xtr)
        Btr, Bva = bits(Xtr, specs), bits(Xva, specs)
        mi = mutual_info(Btr, Ytr)
        rng = np.random.default_rng(self.seed)
        self.models, C, N = [], self.C, self.N
        for l in range(Ytr.shape[1]):
            keep = np.argsort(-mi[:, l])[:self.K]
            xtr, lvtr, M, W = pack(Btr[:, keep])
            xva, _, _, _ = pack(Bva[:, keep])
            st = np.where(rng.random((1, C, M)) < 0.5, N, N + 1).astype(np.int16)
            sel = st > N
            inc = np.zeros((1, C, W), dtype=np.uint64)
            for k in range(M):
                w, b = divmod(k, 64)
                inc[:, :, w] |= sel[:, :, k].astype(np.uint64) << np.uint64(b)
            ninc = sel.sum(2).astype(np.int32)
            ytr = np.ascontiguousarray(Ytr[:, l:l + 1].astype(np.uint8))
            best, bad, keepm = np.inf, 0, None
            for ep in range(self.max_epochs):
                order = rng.permutation(len(Xtr)).astype(np.int32)
                lib.tm_epoch(len(Xtr), order, xtr, lvtr, ytr, 1, C, M, W, self.T, self.s, N, st, inc, ninc)
                v = np.zeros((len(xva), 1), dtype=np.int32)
                lib.tm_score(len(xva), xva, 1, C, W, inc, ninc, v)
                a, b = _logit_fit(v[:, 0].astype(np.float64), Yva[:, l])
                p = np.clip(1 / (1 + np.exp(-(a * v[:, 0] + b))), 1e-6, 1 - 1e-6)
                ll = float(-np.mean(Yva[:, l] * np.log(p) + (1 - Yva[:, l]) * np.log(1 - p)))
                if ll < best - 1e-5:
                    best, bad, keepm = ll, 0, (inc.copy(), ninc.copy(), (a, b), ep)
                else:
                    bad += 1
                    if bad >= self.patience:
                        break
            self.models.append(([specs[k] for k in keep], W) + keepm)
            if log:
                log(f"#   tm label {l}: val log-loss {best:.4f} (epoch {keepm[3]}), {time.time()-t0:.0f}s")
        return self

    def predict(self, X):
        out = np.zeros((len(X), len(self.models)))
        for l, (specs, W, inc, ninc, (a, b), _) in enumerate(self.models):
            x, _, _, _ = pack(bits(X, specs))
            v = np.zeros((len(x), 1), dtype=np.int32)
            self.lib.tm_score(len(x), x, 1, self.C, W, inc, ninc, v)
            out[:, l] = 1 / (1 + np.exp(-(a * v[:, 0] + b)))
        return out
