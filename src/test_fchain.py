"""Correctness checks for fchain.py: exact normalisation, batched vs chained likelihood,
gradients vs finite differences along constraint-preserving directions, training sanity."""
import itertools
import numpy as np
from chain import Batch
from fchain import FChain, _polar

def main():                                                   # a script: nothing runs on import (30 November)
    rng = np.random.default_rng(0)
    feat_card, V, L, chi = [3, 2, 4], 5, 3, 6
    n = 400
    F = np.stack([rng.integers(0, d, n) for d in feat_card], axis=1)
    T = rng.integers(0, V, (n, L))
    B = FChain.index(Batch(F, T, feat_card, V))
    m = FChain(feat_card, V, L, chi, seed=1)

    def norm_err(m):
        worst = 0.0
        for f in itertools.product(*[range(d) for d in feat_card]):
            tot = sum(np.exp(m.seq_logp(f, t)) for t in itertools.product(range(V), repeat=L))
            worst = max(worst, abs(tot - 1))
        return worst
    print(f"max |sum_t p(t|f) - 1| over all configs: {norm_err(m):.2e}")
    assert norm_err(m) < 1e-9
    ref = -np.mean([m.seq_logp(F[i], T[i]) for i in range(n)])
    print(f"nll batched {m.nll(B):.10f} vs chained {ref:.10f}")
    assert abs(m.nll(B) - ref) < 1e-9
    _, Gg, GO, GW = m.grads(B)
    eps, worst = 1e-6, 0.0
    for k in range(m.K):                                    # g_k: free parameters
        for _ in range(6):
            idx = tuple(rng.integers(0, s) for s in m.g[k].shape)
            old = m.g[k][idx]
            m.g[k][idx] = old + eps; up = -m.nll(B)
            m.g[k][idx] = old - eps; dn = -m.nll(B)
            m.g[k][idx] = old
            fd = (up - dn) / (2 * eps)
            worst = max(worst, abs(fd - Gg[k][idx]) / (abs(fd) + 1e-6))
    print(f"g gradient max rel. error: {worst:.2e}"); assert worst < 1e-4
    worst = 0.0
    for j in range(m.L):                                    # O_j: move along the orthogonal group
        for _ in range(4):
            A = rng.normal(size=(chi, chi)); A = A - A.T
            X = m.O[j] @ A
            pred = (GO[j] * X).sum()
            old = m.O[j]
            m.O[j] = _polar(old + eps * X); up = -m.nll(B)
            m.O[j] = _polar(old - eps * X); dn = -m.nll(B)
            m.O[j] = old
            fd = (up - dn) / (2 * eps)
            worst = max(worst, abs(fd - pred) / (abs(fd) + 1e-6))
    print(f"O gradient (tangent) max rel. error: {worst:.2e}"); assert worst < 1e-4
    worst = 0.0
    for j in range(m.L):                                    # W_j: move along unit-norm columns
        for _ in range(4):
            X = rng.normal(size=m.W[j].shape)
            X = X - m.W[j] * (X * m.W[j]).sum(0, keepdims=True)
            pred = (GW[j] * X).sum()
            old = m.W[j]
            w = old + eps * X; m.W[j] = w / np.linalg.norm(w, axis=0, keepdims=True); up = -m.nll(B)
            w = old - eps * X; m.W[j] = w / np.linalg.norm(w, axis=0, keepdims=True); dn = -m.nll(B)
            m.W[j] = old
            fd = (up - dn) / (2 * eps)
            worst = max(worst, abs(fd - pred) / (abs(fd) + 1e-6))
    print(f"W gradient (tangent) max rel. error: {worst:.2e}"); assert worst < 1e-4
    before = m.nll(B)
    h = m.fit_sweeps(B, max_sweeps=20)
    after = m.nll(B)
    print(f"nll {before:.4f} -> {after:.4f} (uniform = {L*np.log(V):.4f}); normalisation error after training {norm_err(m):.2e}")
    assert after < before and norm_err(m) < 1e-8
    assert all(abs(np.linalg.norm(w, axis=0) - 1).max() < 1e-9 for w in m.W)
    assert all(abs(o @ o.T - np.eye(chi)).max() < 1e-9 for o in m.O)
    print("ALL CHECKS PASSED")


if __name__ == "__main__":
    main()
