"""Bounded symbolic feature search inside a single scientific training fold.

Feature screening uses centered unit vectors. A fitted candidate spends one
model slot regardless of how many terms are jointly regressed. Each attempted
feature, including rejected or duplicate ones, spends one feature slot.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
from math import fsum, isfinite

import numpy as np

from ._scientific import ScientificModel, _least_squares


_UNARY = {"abs": np.abs, "square": np.square, "sin": np.sin, "cos": np.cos,
          "exp": np.exp, "decay": lambda x: np.exp(-x), "log": np.log, "sqrt": np.sqrt}
_BINARY = {"*": np.multiply, "+": np.add, "-": np.subtract}


@dataclass(frozen=True)
class _Feature:
    tree: tuple
    values: np.ndarray
    direction: np.ndarray
    size: int


def _text(tree):
    op, child, *rest = tree
    if op == "var":
        return child
    label = _text(child)
    if rest:
        return f"({label}{op}{_text(rest[0])})"
    if op == "decay":
        return f"exp(-({label}))"
    if op == "square":
        return f"({label})**2"
    return f"{op}({label})"


def _evaluate(tree, row):
    op, child, *rest = tree
    if op == "var":
        return row[child]
    x = _evaluate(child, row)
    if rest:
        return _BINARY[op](x, _evaluate(rest[0], row))
    return _UNARY[op](x)


def _direction(values):
    scale = np.max(np.abs(values))
    if not np.isfinite(scale) or scale == 0:
        return None
    v = values / scale
    v -= v.mean()
    length = np.linalg.norm(v)
    return v / length if length > 1e-12 else None


def _children(frontier, roots, first):
    # Generate commutative pairs once. Restrict products at later depths
    # to one raw argument to avoid quadratic growth of the grammar.
    for feature in frontier:
        for op, fn in _UNARY.items():
            yield (op, feature.tree), feature.size + 1, fn, (feature.values,)
    if first:
        pairs = combinations(roots, 2)
    else:
        pairs = ((f, root) for f in frontier for root in roots)
    for left, right in pairs:
        for op in _BINARY if first else ("*",):
            yield ((op, left.tree, right.tree), left.size + right.size + 1,
                   _BINARY[op], (left.values, right.values))


def _pursuit(features, target, slots):
    """Select up to three components with orthogonal residual correlations.

    Multiple starting directions mitigate greedy mistakes on correlated
    features. At each step project out the selected span from both the
    residual and prospective directions before comparing error reductions.
    """
    matrix = np.stack([f.direction for f in features])
    scores = np.abs(matrix @ target)
    order = np.argsort(-scores, kind="stable")
    # Keep a few primitive directions even when nonlinear terms rank first.
    primitives = range(min(8, len(features)))
    anchors = dict.fromkeys([*order[:16], *primitives])
    starts = [(int(i),) for i in anchors]
    if slots == 3:
        # A pair of simple trends can individually look uninformative if
        # their contributions cancel. Also try removing them as a block.
        starts.extend(combinations(primitives, 2))
    choices = [None] * slots
    for start in starts:
        selected, basis = [], []
        residual = target.copy()
        idx = start[0]
        for k in range(slots):
            v = matrix[idx].copy()
            for u in basis:
                v -= (v @ u) * u
            length = np.linalg.norm(v)
            if length < 1e-6:
                break
            u = v / length
            basis.append(u)
            selected.append(idx)
            residual -= (residual @ u) * u
            error = float(np.linalg.norm(residual))
            key = (max(error, 1e-12), sum(features[i].size for i in selected), tuple(sorted(selected)))
            if choices[k] is None or key < choices[k]:
                choices[k] = key
            if error <= 1e-12 or k + 1 == slots:
                break
            if k + 1 < len(start):
                idx = start[k + 1]
                continue
            remaining = 1 - sum(np.square(matrix @ u) for u in basis)
            gain = np.square(matrix @ residual) / np.maximum(remaining, 1e-12)
            gain[remaining < 1e-12] = 0
            gain[selected] = 0
            idx = int(np.argmax(gain))
            if gain[idx] <= 0:
                break
    return choices


def _joint_fit(parts, y):
    """Refit every coefficient together, including the intercept."""
    design = np.column_stack([np.ones(len(y)), *(part.values for part in parts)])
    scale = float(np.max(np.abs(y)))
    weights = _least_squares(design, y / scale, design.shape[1]) * scale
    if not np.isfinite(weights).all():
        return None
    intercept, *coeff = map(float, weights)
    terms = tuple(part.tree for part in parts)
    formula = repr(intercept) + "".join(f"{c:+}*{_text(t)}" for c, t in zip(coeff, terms))

    def predict(row):
        with np.errstate(over="raise", divide="raise", invalid="raise"):
            values = [c * float(_evaluate(t, row)) for c, t in zip(coeff, terms)]
            result = fsum([intercept, *values])
        if not isfinite(result):
            raise ValueError("nonfinite composition")
        return result

    size = 1 + sum(1 + part.size for part in parts)
    return ScientificModel("composition", formula, size, predict), terms


def _priority(feature, target):
    # Correlation alone can discard a coordinate before a non-monotone
    # transform makes it useful. Compare neighbouring responses along
    # each candidate direction. Both centered vectors have unit norm.
    order = np.argsort(feature.direction, kind="stable")
    delta = np.diff(target[order])
    smooth = 1 - 0.5 * float(delta @ delta)
    linear = abs(float(feature.direction @ target))
    return max(linear * linear, smooth), linear


def compose(data, names, *, slots, max_features, max_depth, ranking):
    """Return one learning rule per component count and the screening cost."""
    empty = [(None, ())] * slots
    y = np.asarray(data.train_y)
    target = _direction(y)
    if target is None or not names or len(y) < 2 * (slots + 1):
        return empty, 0
    pool, seen = [], set()
    attempted = 0

    def add(tree, values, size):
        if not np.isfinite(values).all():
            return
        key = values.tobytes()
        if key in seen:
            return
        direction = _direction(values)
        if direction is not None:
            seen.add(key)
            pool.append(_Feature(tree, values, direction, size))

    for name in names[:max_features]:
        attempted += 1
        add(("var", name), np.array([r[name] for r in data.train_x]), 1)
    if not pool:
        return empty, attempted
    roots = frontier = list(pool)
    choices = [None] * slots
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        for depth in range(1, max_depth + 1):
            start = len(pool)
            # Leave room to expand useful intermediate representations.
            levels = max_depth + 1 - depth
            ceiling = attempted + (max_features - attempted + levels - 1) // levels
            for tree, size, fn, args in _children(frontier, roots, depth == 1):
                if attempted >= ceiling:
                    break
                attempted += 1
                try:
                    add(tree, fn(*args), size)
                except ArithmeticError:
                    continue
            choices = _pursuit(pool, target, slots)
            if any(key and key[0] <= 1e-12 for key in choices):
                break
            if start == len(pool) or attempted == max_features:
                break
            if ranking == "linear":
                frontier = sorted(pool[start:], key=lambda f: -abs(f.direction @ target))
            else:
                frontier = sorted(pool[start:], key=lambda f: _priority(f, target), reverse=True)

        result = []
        for key in choices:
            fitted = None
            if key:
                try:
                    fitted = _joint_fit([pool[i] for i in key[2]], y)
                except (ArithmeticError, ValueError, np.linalg.LinAlgError):
                    pass
            result.append(fitted or (None, ()))
    return result, attempted
