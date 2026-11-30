"""Correctness checks for chain.py on a tiny instance (brute force + finite differences)."""
import itertools
import numpy as np
from chain import Chain, Batch

def main():                                                   # a script: nothing runs on import (30 November)
    rng = np.random.default_rng(0)
    feat_card, V, L, chi = [3, 2, 4], 5, 3, 6
    n = 400
    F = np.stack([rng.integers(0, d, n) for d in feat_card], axis=1)
    T = rng.integers(0, V, (n, L))
    B = Batch(F, T, feat_card, V)

    for mode in ("born", "nonneg"):
        m = Chain(feat_card, V, L, chi, mode=mode, seed=1)
        # 1. conditional distribution sums to one for every feature config
        worst = 0.0
        for f in itertools.product(*[range(d) for d in feat_card]):
            tot = sum(np.exp(m.seq_logp(f, t)) for t in itertools.product(range(V), repeat=L))
            worst = max(worst, abs(tot - 1))
        print(f"[{mode}] max |sum_t p(t|f) - 1| over all configs: {worst:.2e}")
        assert worst < 1e-9
        # 2. batched nll equals chained exact conditionals
        ref = -np.mean([m.seq_logp(F[i], T[i]) for i in range(n)])
        print(f"[{mode}] nll batched {m.nll(B):.10f} vs chained {ref:.10f}")
        assert abs(m.nll(B) - ref) < 1e-9
        # 3. gradients vs central finite differences (encoder: free; decoder: ambient direction)
        _, genc, gdec = m.grads(B)
        eps, worst = 1e-6, 0.0
        # reference: log-likelihood with the normaliser computed by brute force over all programs
        def loglik_free(model):
            """log-lik with decoder treated as free tensors: uses explicit normaliser by brute force."""
            tot = 0.0
            cache = {}
            for i in range(n):
                f = tuple(F[i])
                if f not in cache:
                    v = np.ones(1)
                    for k, fk in enumerate(f):
                        v = v @ model.enc[k][:, fk, :]
                    amps = {}
                    for t in itertools.product(range(V), repeat=L):
                        a = v
                        for j, tj in enumerate(t):
                            a = a @ model.dec[j][:, tj, :]
                        amps[t] = a[0]
                    cache[f] = amps
                amps = cache[f]
                if model.mode == "born":
                    z = sum(x * x for x in amps.values())
                    tot += np.log(amps[tuple(T[i])] ** 2 / z)
                else:
                    z = sum(amps.values())
                    tot += np.log(amps[tuple(T[i])] / z)
            return tot / n
        base = loglik_free(m)
        assert abs(base + m.nll(B)) < 1e-9, (base, m.nll(B))
        for k in range(m.K):                                   # encoder gradient, random directions
            for _ in range(4):
                X = rng.normal(size=m.enc[k].shape)
                pred = (genc[k] * X).sum()
                old = m.enc[k]
                m.enc[k] = old + eps * X
                up = loglik_free(m)
                m.enc[k] = old - eps * X
                dn = loglik_free(m)
                m.enc[k] = old
                fd = (up - dn) / (2 * eps)
                worst = max(worst, abs(fd - pred) / (abs(fd) + 1e-6))
        print(f"[{mode}] encoder gradient max rel. error vs finite differences: {worst:.2e}")
        assert worst < 1e-5
        # decoder: compare along tangent directions that keep the constraint to first order
        worst = 0.0
        for j in range(m.L):
            A = m.dec[j]
            cin = A.shape[0]
            for _ in range(4):
                X = rng.normal(size=A.shape)
                if mode == "born":                             # tangent of the Stiefel manifold
                    Q, Xm = A.reshape(cin, -1), X.reshape(cin, -1)
                    XQ = Xm @ Q.T
                    X = (Xm - 0.5 * (XQ + XQ.T) @ Q).reshape(A.shape)
                else:                                          # tangent of row-stochastic simplex
                    X = X - X.mean(axis=(1, 2), keepdims=True)
                pred = (gdec[j] * X).sum()
                m.dec[j] = A + eps * X
                up = loglik_free(m)
                m.dec[j] = A - eps * X
                dn = loglik_free(m)
                m.dec[j] = A
                fd = (up - dn) / (2 * eps)
                worst = max(worst, abs(fd - pred) / (abs(fd) + 1e-6))
        print(f"[{mode}] decoder tangent-gradient max rel. error vs finite differences: {worst:.2e}")
        assert worst < 1e-5
        # 4. training lowers the nll and keeps exact normalisation
        before = m.nll(B)
        if mode == "born":
            m.fit_sweeps(B, max_sweeps=15)
        else:
            m.fit_adam(B, max_iters=150)
        after = m.nll(B)
        worst = 0.0
        for f in itertools.product(*[range(d) for d in feat_card]):
            tot = sum(np.exp(m.seq_logp(f, t)) for t in itertools.product(range(V), repeat=L))
            worst = max(worst, abs(tot - 1))
        print(f"[{mode}] nll {before:.4f} -> {after:.4f} (uniform = {L*np.log(V):.4f}); normalisation error after training {worst:.2e}")
        assert after < before and worst < 1e-8
    print("ALL CHECKS PASSED")


if __name__ == "__main__":
    main()
