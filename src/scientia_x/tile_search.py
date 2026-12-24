"""Finite search over canonical decompositions of a known prompt.

A program is a nonincreasing tuple of tile sizes. Exactness concerns the
supplied additive cost only. A hardware measurement must decide deployment.
"""


def _bounds(length, maximum):
    if (type(length) is not int or not 1 <= length <= 256 or
            type(maximum) is not int or not 1 <= maximum <= 16):
        raise ValueError("tile search bounds")


def balanced(length, maximum):
    """Minimum pass count with large leading tiles and no lone tail if feasible."""
    _bounds(length, maximum)
    q, r = divmod(length, maximum)
    if q and r == 1 and maximum >= 3:
        return (maximum,) * (q - 1) + ((maximum + 2) // 2, (maximum + 1) // 2)
    return (maximum,) * q + ((r,) if r else ())


def programs(length, costs, k=8):
    """Return up to k cheapest distinct partitions. costs[i-1] prices tile i.

    After adding each denomination, a solution either omits it or extends
    a smaller sum with that denomination. Each sublist needs only its first
    k entries because prefixing the same tile preserves the total ordering.
    Integer cost units keep near ties reproducible.
    """
    _bounds(length, len(costs))
    if type(k) is not int or not 1 <= k <= 32 or any(
            type(c) is not int or not 0 < c <= 10**15 for c in costs):
        raise ValueError("invalid cost or search budget")
    best = [[] for _ in range(length+1)]
    best[0] = [(0, ())]
    for b, cost in enumerate(costs, 1):
        for n in range(b, length+1):
            additions = [(v+cost, (b,)+p) for v, p in best[n-b]]
            best[n] = sorted(best[n]+additions, key=lambda x: (x[0], len(x[1]), x[1]))[:k]
    return best[length]
