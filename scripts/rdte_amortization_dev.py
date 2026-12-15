"""Development-only, paired CPU/wall amortization arithmetic (not an experiment runner)."""
from fractions import Fraction
from statistics import median

OUTCOMES = {"verified", "abstained", "exhausted", "invalid-proof", "execution-error"}
REUSES = (1, 10, 100, 1000, 10000)


def _cost(samples, metric):
    if len(samples) != 5:
        raise ValueError("expected five paired measurements")
    acquisition, evaluation = [], []
    for sample in samples:
        a, t, n = sample[f"acquisition_{metric}_ns"], sample[f"batch_{metric}_ns"], sample["batch_size"]
        if any(type(x) is not int for x in (a, t, n)) or min(a, t) < 0 or n < 1:
            raise ValueError("expected nonnegative integer ns and positive batch size")
        acquisition.append(a)
        evaluation.append(Fraction(t, n))
    return median(acquisition), median(evaluation)


def _window(extra, slope):
    # For integer N >= 1, return the inclusive range where extra + slope*N < 0.
    if slope < 0:
        return (max(1, extra // -slope + 1), None)
    if slope == 0:
        return (1, None) if extra < 0 else None
    last = -(extra // slope) - 1  # ceil(-extra / slope) - 1
    return (1, last) if last >= 1 else None


def report(portfolio_status, baseline_status, portfolio_samples=None, baseline_samples=None):
    """Samples in prepaired repeat order, including all required acquisition/proof costs.

    Raw batch measurements are normalized exactly; CPU and wall never mix.
    Fractions in the output express nanoseconds, not operations or work units.
    """
    if portfolio_status not in OUTCOMES or baseline_status not in OUTCOMES:
        raise ValueError("unknown arm outcome")
    result = {"portfolio_status": portfolio_status, "baseline_status": baseline_status, "metrics": None}
    if "invalid-proof" in (portfolio_status, baseline_status):
        return dict(result, comparison="invalid-proof")
    if (portfolio_status, baseline_status) != ("verified", "verified"):
        return dict(result, comparison="not-jointly-verified")
    if portfolio_samples is None or baseline_samples is None:
        return dict(result, comparison="missing-timing")
    metrics = {}
    try:
        for unit in ("cpu", "wall"):
            pa, pe = _cost(portfolio_samples, unit)
            ba, be = _cost(baseline_samples, unit)
            extra, slope = pa - ba, pe - be
            metrics[f"{unit}_ns"] = {
                "acquisition_delta": extra,
                "per_evaluation_delta": slope,
                "total_delta_at_reuse": {n: extra + n * slope for n in REUSES},
                "strictly_cheaper_reuse_window": _window(extra, slope),
            }
    except (TypeError, KeyError, ValueError):
        return dict(result, comparison="invalid-or-incomplete-timing")
    return dict(result, comparison="measured", metrics=metrics)


def _self_test():
    from itertools import product
    for extra, slope in product(range(-7, 8), repeat=2):
        for d in (1, 2, 5):
            slope = Fraction(slope, d)
            window = _window(extra, slope)
            for n in range(1, 100):
                actual = bool(window and window[0] <= n and (window[1] is None or n <= window[1]))
                if actual != (extra + n * slope < 0):
                    raise AssertionError((extra, slope, n, window))

    def sample(a, b, wa, wb):
        return {"acquisition_cpu_ns": a, "batch_cpu_ns": b, "acquisition_wall_ns": wa,
                "batch_wall_ns": wb, "batch_size": 2}

    p = [sample(5, 1, 1, 8)] * 5
    b = [sample(1, 5, 7, 2)] * 5
    result = report("verified", "verified", p, b)
    assert result["metrics"]["cpu_ns"]["strictly_cheaper_reuse_window"] == (3, None)
    assert result["metrics"]["wall_ns"]["strictly_cheaper_reuse_window"] == (1, 1)
    assert result["metrics"]["cpu_ns"]["total_delta_at_reuse"][10] == -16
    assert report("verified", "verified")["comparison"] == "missing-timing"
    assert report("verified", "verified", p[:4], b)["comparison"] == "invalid-or-incomplete-timing"
    assert report("verified", "verified", [dict(p[0], batch_size=0)] * 5, b)["metrics"] is None
    for status in sorted(OUTCOMES - {"verified"}):
        result = report("verified", status, p, b)
        assert result["baseline_status"] == status and result["metrics"] is None
    assert report("invalid-proof", "exhausted")["comparison"] == "invalid-proof"
    print("Synthetic amortization controls passed; no benchmark data read.")


if __name__ == "__main__":
    _self_test()
