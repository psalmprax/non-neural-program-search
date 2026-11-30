"""Checks for the second-study code: tensor-train gradients, log-linear embedding, tree tensor network,
online count updates, search soundness."""
import numpy as np
import lab, tt
from dsl import make_dataset, run

def main():                                                   # a script: nothing runs on import (30 November)
    rng = np.random.default_rng(0)
    cards = [3, 2, 4, 25, 5, 3, 2]
    n = 3000
    X = np.stack([rng.integers(0, d, n) for d in cards], 1)
    y = (X[:, 0] * 3 + X[:, 2] * X[:, 1] + X[:, 3] + X[:, 5] * X[:, 6]) % 24      # needs feature interactions
    Xv, yv = X[:500], y[:500]

    # 1. per-core gradient of the tensor-train loss vs finite differences (softmax and Born read-outs)
    for readout, eps in (("softmax", 1e-6), ("born", 1e-9)):
        m = tt.TT(chi=26, readout=readout, max_sweeps=0).fit(X, y, Xv, yv, cards)
        D = tt.Agg(X, y, cards)
        k = 2
        ls = m._forward(D)
        R = np.broadcast_to(m.W, (D.m, m.chi, 24)).copy()
        for j in range(m.N - 1, k, -1):
            Rn = np.zeros((D.m, m.A[j].shape[0], 24))
            for v, idx in D.g[j]:
                Rn[idx] = np.matmul(m.A[j][:, v, :], R[idx])
            R = Rn
        f = np.zeros((D.m, 24))
        for v, idx in D.g[k]:
            f[idx] = np.matmul((ls[k][idx] @ m.A[k][:, v, :])[:, None, :], R[idx])[:, 0, :]
        loss, g = m._loss_grad_f(f, D)
        assert abs(loss - m.loss(D)) < 1e-9
        G = np.zeros(m.A[k].shape)
        for v, idx in D.g[k]:
            G[:, v, :] = ls[k][idx].T @ np.matmul(R[idx], g[idx][:, :, None])[:, :, 0]
        Xd = rng.normal(size=G.shape)
        old = m.A[k]
        m.A[k] = old + eps * Xd; up = m.loss(D)
        m.A[k] = old - eps * Xd; dn = m.loss(D)
        m.A[k] = old
        err = abs((up - dn) / (2 * eps) - (G * Xd).sum()) / abs((up - dn) / (2 * eps))
        print(f"tensor train ({readout}) core gradient rel. error: {err:.1e}")
        assert err < 1e-4

    # 2. the log-linear model is embedded exactly (up to the small symmetry-breaking noise), and sweeps go below it
    ll = lab.LogLinear(False, Cs=(2.0,)).fit(X, y, Xv, yv, cards)
    m = tt.TT(chi=32, max_sweeps=3, inner=6).fit(X, y, Xv, yv, cards)
    print(f"log-linear val nll {lab.nll_rows(ll, Xv, yv):.3f} | tensor train: start {m.hist[0][2]:.3f} -> after sweeps {m.hist[-1][2]:.3f}")
    assert abs(m.hist[0][2] - lab.nll_rows(ll, Xv, yv)) < 0.1 and m.hist[-1][2] < 0.5 * m.hist[0][2]
    t = tt.TTN(26, max_sweeps=3).fit(X, y, Xv, yv, cards)
    print(f"tree tensor network: start {t.hist[0][2]:.3f} -> after sweeps {t.hist[-1][2]:.3f}")
    assert t.hist[-1][2] < 0.5 * t.hist[0][2]
    for model in (m, t):                                   # single-row inference agrees with the batched loss
        assert abs(sum(model.p(tuple(r)).sum() for r in X[:20]) - 20) < 1e-9

    # 3. count-based learner: one-at-a-time updates equal batch counting
    a = lab.AODE(alpha=0.5).fit(X[:400], y[:400], X[:0], y[:0], cards)
    b = lab.AODE().init_empty(cards, alpha=0.5)
    for r, c in zip(X[:400], y[:400]):
        b.add(r, c)
    assert np.allclose(a.M, b.M) and np.allclose(a.p(X[7]), b.p(X[7]))
    print("AODE online == batch: OK")

    # 4. search soundness: every returned program solves its task; de-duplication never changes that
    tasks = make_dataset(60, "uniform", 777)
    P = lab.Proto("exec")
    for dd in (True, False):
        for tsk in tasks:
            c, prog = lab.lab_search(lab.Blind(), P, tsk, 600, dedupe=dd)
            if prog is not None:
                assert [run(list(prog), a) for a in tsk["ins"]] == tsk["outs"] and 1 <= c <= 600
    print("search returns only verified programs: OK")
    print("ALL CHECKS PASSED")


if __name__ == "__main__":
    main()
