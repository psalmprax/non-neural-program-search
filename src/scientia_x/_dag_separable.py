"""Exact rank-one coefficient splits over disjoint variable sets."""


def separable_factors(p, d, budget):
    """Yield rational factors of a canonical sparse polynomial.

    Caller validates dimension, polynomial bounds and coefficient encoding.
    A partition is considered only once (axis zero lies on the left).
    Full Cartesian support and exact cross-products are required.
    """
    if len(p) < 4:
        return
    for mask in range(1, (1 << d) - 1, 2):
        budget.charge(1 + len(p))
        matrix = {}
        for e, c in p.items():
            a = tuple(k if mask & (1 << j) else 0 for j, k in enumerate(e))
            b = tuple(k if not mask & (1 << j) else 0 for j, k in enumerate(e))
            matrix[a, b] = c
        rows = sorted({a for a, _ in matrix})
        cols = sorted({b for _, b in matrix})
        if min(len(rows), len(cols)) < 2 or len(rows) * len(cols) != len(matrix):
            continue
        pivot = matrix[rows[0], cols[0]]
        left = {a: matrix[a, cols[0]] for a in rows}
        right = {b: matrix[rows[0], b] / pivot for b in cols}
        budget.charge(2 * len(matrix) + len(cols))
        if all(matrix[a, b] == left[a] * right[b] for a in rows for b in cols):
            yield left, right
