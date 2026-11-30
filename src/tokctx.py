"""Side contexts for token streams (study 18): views of the past that a context of "the last k whole tokens" cannot
express. A token is (high part << low_bits) | low part, here category and amount quartile. Every context at position t
uses only earlier tokens of the same stream (streams are separated by -1). The values are context ids for ctxmix
(kind 2); what they mean:

  cat1..cat4   the high parts (categories) of the last 1..4 tokens, ignoring the low parts
  set8, set32  WHICH minority categories occurred among the last 8 / 32 tokens, in any order (minority = every
               category except the most frequent one of the training tokens)
  ever         which categories occurred so far in the stream
  last         the last minority category and how long ago (1, 2, 3-4, 5-8, 9-16, 17-32, longer)
  rate16       how many of the last 16 tokens were minority tokens
  pos<w>       how far into the stream we are: the number of earlier tokens in steps of w, never more than `cap`
               (a stream that started at the same time as all others drifts with the calendar; cap is where the
               training streams end, so later positions use what was learned from the latest training period)
  ntrate       the share of minority tokens in the stream so far (0, under 5, 10, 15, 20, 30, 50 percent, more), with
               fewer than 10 earlier tokens kept apart
  a*b          two of the contexts above taken together (a joint context)
  hab<c>       for one category c: how often it occurred so far in the stream (0, 1, 2, 3-4, 5-8, more) and how long
               ago the last time was. One such context per category lets the mixer combine "habit and recency" of
               every category; habit_names(K, major) lists them for all minority categories.
"""
import numpy as np

NAMES = ["cat1", "cat2", "cat3", "cat4", "set8", "set32", "ever", "last", "rate16"]


def habit_names(K, major):
    return [f"hab{c}" for c in range(K) if c != major]


def side_contexts(S, low_bits, major, names=NAMES, cap=None, K=None):
    """K: the number of categories, fixed on the training stream. Given, every key has the same meaning on any
    stream (a category unseen in training is coded like "no token"; products use a fixed multiplier). Not given,
    K is taken from this stream, as in study 18, so keys of two streams agree only if both hold the same largest
    category (kept so that study 18 runs as it ran)."""
    S = np.asarray(S)
    n, idx, real = len(S), np.arange(len(S)), np.asarray(S) >= 0
    first = np.maximum.accumulate(np.where(~real, idx, -1))                 # the boundary that opened the current stream
    h = np.where(real, S >> low_bits, -1)
    fixed = K is not None
    if fixed:
        K = int(K)
        h = np.where(h >= K, -1, h)                                         # unseen in training: like no token
        real = real & (h >= 0)
    else:
        K = int(h.max()) + 1
    assert K <= 62, "side contexts keep one bit per category in a 64-bit number: at most 62 categories"
    BIG = 1 << 30
    since = np.full((n, K), BIG, dtype=np.int64)                             # tokens since the last occurrence of each category
    for c in range(K):
        last = np.maximum.accumulate(np.where(h == c, idx, -1))
        prev = np.r_[-1, last[:-1]]
        since[:, c] = np.where(prev > first, idx - prev, BIG)
    minor = np.array([c != major for c in range(K)])
    bit = (np.int64(1) << np.arange(K, dtype=np.int64)) * minor
    out = {}
    for k in (1, 2, 3, 4):
        if f"cat{k}" in names:
            v = np.zeros(n, dtype=np.int64)
            for j in range(1, k + 1):
                ok = (idx - j) > first
                v = v * (K + 1) + np.where(ok & (h[np.maximum(idx - j, 0)] >= 0), h[np.maximum(idx - j, 0)], K)
            out[f"cat{k}"] = v
    for W in (8, 32):
        if f"set{W}" in names:
            out[f"set{W}"] = ((since <= W) * bit).sum(1)
    if "ever" in names:
        out["ever"] = ((since < BIG) * bit).sum(1)
    if "last" in names:
        sm = np.where(minor, since, BIG)
        c, dist = sm.argmin(1), sm.min(1)
        b = np.digitize(dist, [2, 3, 5, 9, 17, 33])                          # 0: one ago ... 6: longer or never
        out["last"] = np.where(dist < BIG, c * 8 + b, K * 8)
    if "rate16" in names:
        cm = np.cumsum(real & (h != major))
        lo = np.maximum(idx - 17, first)
        if fixed:                                                           # counts before a stream with no boundary in front start at 0
            cz = np.r_[0, cm]
            out["rate16"] = cz[idx] - cz[lo + 1]
        else:
            out["rate16"] = cm[np.maximum(idx - 1, 0)] - cm[np.maximum(lo, 0)]
    if any("ntrate" in nm for nm in names):
        cm_ = np.cumsum(real & (h != major))
        seen = idx - first - 1
        k = (np.r_[0, cm_][idx] - np.r_[0, cm_][first + 1]) if fixed else cm_[np.maximum(idx - 1, 0)] - cm_[np.maximum(first, 0)]
        rate = k / np.maximum(seen, 1)
        out["ntrate"] = np.where(seen < 10, 9, np.digitize(rate, [1e-9, 0.05, 0.10, 0.15, 0.20, 0.30, 0.50]))
    for nm in names:
        if nm.startswith("pos"):
            seen = idx - first - 1
            out[nm] = np.minimum(seen, cap if cap is not None else BIG) // int(nm[3:])
        if nm.startswith("hab"):
            c = int(nm[3:])
            cs = np.cumsum(h == c)
            cnt = cs[np.maximum(idx - 1, 0)] - cs[np.maximum(first, 0)]
            out[nm] = np.digitize(cnt, [1, 2, 3, 5, 9]) * 8 + np.digitize(since[:, c], [2, 3, 5, 9, 17, 33, BIG])
    for nm in names:
        if "*" in nm:
            a, b = nm.split("*")
            for part in (a, b):
                if part not in out:
                    out[part] = side_contexts(S, low_bits, major, [part], cap, K if fixed else None)[:, 0]
            out[nm] = out[a] * (1000003 if fixed else int(out[b].max()) + 1) + out[b]
    return np.stack([out[k] for k in names], 1).astype(np.int64)
