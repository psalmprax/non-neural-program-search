"""Small postfix programs for ordering centered, unit-length feature vectors."""

SIGNALS = ("linear", "smooth", "simple", "quadratic", "rank", "concentration")
_BINARY = {"max": max, "min": min, "mean": lambda x, y: (x + y)/2, "mul": lambda x, y: x*y}
OPERATORS = tuple(_BINARY)
HYBRID = ("linear", "smooth", "max")


def validate_rule(tokens) -> tuple[str, ...]:
    if type(tokens) not in (tuple, list) or not 1 <= len(tokens) <= 7:
        raise ValueError("ranking requires one to seven postfix tokens")
    depth = 0
    for token in tokens:
        if type(token) is not str:
            raise ValueError("expected a ranking token")
        if token in SIGNALS:
            depth += 1
        elif token in OPERATORS and depth >= 2:
            depth -= 1
        else:
            raise ValueError("unknown ranking token or missing operands")
    if depth != 1:
        raise ValueError("ranking must produce exactly one score")
    return tuple(tokens)


def _centered(values):
    import numpy as np

    centered = values - values.mean()
    norm = np.linalg.norm(centered)
    return centered / norm if norm > 1e-12 else np.zeros_like(centered)


def _ranks(values):
    import numpy as np

    # Give equal observations their average rank for Spearman correlation.
    _, index, counts = np.unique(values, return_inverse=True, return_counts=True)
    midpoints = counts.cumsum() - (counts + 1)/2
    return _centered(midpoints[index])


def priority_key(ranking, target):
    """Build a descending sort key for a single fold. Ties favor correlation."""
    import numpy as np

    if ranking == "linear":
        return lambda f: abs(f.direction @ target)
    rule = HYBRID if ranking == "hybrid" else validate_rule(ranking)
    target_rank = _ranks(target) if "rank" in rule else None

    def key(feature):
        x = feature.direction
        linear = abs(float(x @ target))
        signals = {"linear": min(1.0, linear * linear), "simple": 1 / feature.size}
        if "smooth" in rule:
            delta = np.diff(target[np.argsort(x, kind="stable")])
            smooth = 1 - 0.5 * float(delta @ delta)
            if rule == HYBRID:
                # Preserve the original ordering, even at roundoff near 1.
                return max(linear * linear, smooth), linear
            signals["smooth"] = max(0.0, smooth)
        if "quadratic" in rule:
            signals["quadratic"] = min(1.0, float(_centered(x*x) @ target)**2)
        if "rank" in rule:
            signals["rank"] = min(1.0, float(_ranks(x) @ target_rank)**2)
        if "concentration" in rule:
            square = x*x
            signals["concentration"] = min(1.0, float(square @ square))

        stack = []
        for token in rule:
            if token in signals:
                stack.append(signals[token])
            else:
                right = stack.pop()
                stack[-1] = _BINARY[token](stack[-1], right)
        return stack[0], linear

    return key
