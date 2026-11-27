"""Interpolated Kneser-Ney n-grams of every order 1..N in one vectorised pass (numpy only), for long streams.

S: integer symbols with -1 at stream boundaries. Counts come from the positions in train_mask; the result is
the log-probability (nats) of the symbol at each position in eval_mask under the model of each order. Contexts
never cross a stream boundary. One absolute discount d; the lowest level backs off to the uniform distribution."""
import numpy as np

P1, P2 = np.uint64(1000003), np.uint64(0x9E3779B97F4A7C15)


def _lookup(keys, vals, q):
    if len(keys) == 0:
        return np.zeros(len(q))
    i = np.minimum(np.searchsorted(keys, q), len(keys) - 1)
    return np.where(keys[i] == q, vals[i], 0)


def _pair_stats(Hk, sym, pos):
    """Unique (context, symbol) pairs over positions pos: keys, counts, representative positions, and per context
    the total count and the number of distinct symbols."""
    uk, first, cnt = np.unique(Hk[pos] * P2 + sym[pos], return_index=True, return_counts=True)
    rep = pos[first]
    cu, inv = np.unique(Hk[rep], return_inverse=True)
    return uk, cnt.astype(np.float64), rep, cu, np.bincount(inv, weights=cnt).astype(np.float64), np.bincount(inv).astype(np.float64)


def kneser_ney(S, train_mask, eval_mask, V, max_order, d=0.75):
    S = np.asarray(S)
    n, idx, isb = len(S), np.arange(len(S)), np.asarray(S) < 0
    lb = np.empty(n, dtype=np.int64)                          # index of the last boundary strictly before t
    lb[0] = -1
    lb[1:] = np.maximum.accumulate(np.where(isb, idx, -1))[:-1]
    code = (np.where(isb, V, S).astype(np.int64) + 1).astype(np.uint64)
    sym = code
    tr, ev = np.flatnonzero(train_mask & ~isb), np.flatnonzero(eval_mask & ~isb)

    def extend(Hk, m):                                        # hash of the m symbols before t from that of m - 1
        prev = np.full(n, np.uint64(V + 2), dtype=np.uint64)
        ok = (idx - m) > lb
        prev[ok] = code[idx[ok] - m]
        return Hk * P1 + prev

    out, M = {}, max_order - 1
    Hk = np.zeros(n, dtype=np.uint64)
    cur = _pair_stats(Hk, sym, tr)
    pc = np.full(len(ev), 1.0 / V)
    for k in range(M + 1):
        uk, cnt, rep, cu, tot, T = cur
        q, qc = Hk[ev] * P2 + sym[ev], Hk[ev]
        c_pair, c_ctx, t_ctx = _lookup(uk, cnt, q), _lookup(cu, tot, qc), _lookup(cu, T, qc)
        out[k + 1] = np.log(np.where(c_ctx > 0, (np.maximum(c_pair - d, 0) + d * t_ctx * pc) / np.maximum(c_ctx, 1), pc))
        if k < M:
            Hn = extend(Hk, k + 1)
            nxt = _pair_stats(Hn, sym, tr)
            rep1 = nxt[2]                                     # continuation counts at level k: distinct symbols before (context, symbol)
            uk2, first2, cc = np.unique(Hk[rep1] * P2 + sym[rep1], return_index=True, return_counts=True)
            cu2, inv2 = np.unique(Hk[rep1[first2]], return_inverse=True)
            tot2, T2 = np.bincount(inv2, weights=cc), np.bincount(inv2).astype(np.float64)
            c_pair, c_ctx, t_ctx = _lookup(uk2, cc.astype(np.float64), q), _lookup(cu2, tot2, qc), _lookup(cu2, T2, qc)
            pc = np.where(c_ctx > 0, (np.maximum(c_pair - d, 0) + d * t_ctx * pc) / np.maximum(c_ctx, 1), pc)
            Hk, cur = Hn, nxt
    return ev, out
