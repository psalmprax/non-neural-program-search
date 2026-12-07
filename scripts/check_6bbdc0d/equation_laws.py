"""What does 'validated' mean for the sparse polynomial equation adapter once data are noisy?

Twelve textbook relations (six inside the degree<=3 polynomial family, six outside), 1% noise.
Two settings for the held-out splits: (a) every split drawn from the training range,
(b) forward and replication splits drawn from a wider range (true extrapolation).
Also two null problems (y independent of x).
"""
import sys, json
import numpy as np
SRC = sys.argv[1]
sys.path.insert(0, SRC)
import scientific_search as S
from equation_discovery import SparsePolynomialEquationAdapter

LAWS = [
    # name, feature names, function, true support (sorted tuple of sorted index tuples) or None
    ("F = m a", ["m", "a"], lambda x: x[:, 0] * x[:, 1], ((0, 1),)),
    ("E = m v^2 / 2", ["m", "v"], lambda x: 0.5 * x[:, 0] * x[:, 1] ** 2, ((0, 1, 1),)),
    ("s = v t + a t^2 / 2", ["v", "t", "a"], lambda x: x[:, 0] * x[:, 1] + 0.5 * x[:, 2] * x[:, 1] ** 2, ((0, 1), (1, 1, 2))),
    ("P = I^2 R", ["I", "R"], lambda x: x[:, 0] ** 2 * x[:, 1], ((0, 0, 1),)),
    ("U = m g h", ["m", "g", "h"], lambda x: x[:, 0] * x[:, 1] * x[:, 2], ((0, 1, 2),)),
    ("y = 3 + 2 x1 - x2^2 / 2", ["x1", "x2"], lambda x: 3 + 2 * x[:, 0] - 0.5 * x[:, 1] ** 2, ((0,), (1, 1))),
    ("T = 2 pi sqrt(L / g)", ["L", "g"], lambda x: 2 * np.pi * np.sqrt(x[:, 0] / x[:, 1]), None),
    ("F = q1 q2 / r^2", ["q1", "q2", "r"], lambda x: x[:, 0] * x[:, 1] / x[:, 2] ** 2, None),
    ("N = N0 exp(-k t)", ["N0", "k", "t"], lambda x: x[:, 0] * np.exp(-x[:, 1] * x[:, 2]), None),
    ("y = sin(x)", ["x"], lambda x: np.sin(x[:, 0]), None),
    ("I = V / R", ["V", "R"], lambda x: x[:, 0] / x[:, 1], None),
    ("E = m / sqrt(1 - v^2)", ["m", "v"], lambda x: x[:, 0] / np.sqrt(1 - (x[:, 1] / 4.0) ** 2), None),
]


def make(law, seed, wide_forward, noise=0.01, lo=1.0, hi=3.0):
    name, names, f, _ = law
    rng = np.random.default_rng(seed)
    d = len(names)
    sd = float(np.std(f(rng.uniform(lo, hi, size=(4000, d)))))

    def sample(n, a=lo, b=hi):
        x = rng.uniform(a, b, size=(n, d))
        return x, f(x) + rng.normal(0, noise * sd, size=n)

    xt, yt = sample(200); xa, ya = sample(100)
    s1 = sample(120); s2 = sample(120)
    if wide_forward:
        xf, yf = sample(120, lo, hi + 0.5 * (hi - lo)); xr, yr = sample(120, lo, hi + 0.5 * (hi - lo))
    else:
        xf, yf = sample(120); xr, yr = sample(120)
    return {"x_train": xt, "y_train": yt, "x_adjudication": xa, "y_adjudication": ya,
            "stability_splits": [{"x": s1[0], "y": s1[1]}, {"x": s2[0], "y": s2[1]}],
            "x_forward": xf, "y_forward": yf, "x_replication": xr, "y_replication": yr,
            "feature_names": names}


def run(problem, max_degree=3, max_terms=3):
    ad = SparsePolynomialEquationAdapter(max_degree=max_degree, max_terms=max_terms)
    r = S.run_scientific_search(ad, problem, budget=S.ScientificBudget(time_limit_seconds=120, max_candidates=20000),
                                proposal_space_complete=False)
    return r


rows = []
for wide in (False, True):
    for law in LAWS:
        name, names, f, true = law
        per_seed = []
        for seed in range(5):
            r = run(make(law, 100 + seed, wide))
            val = r["validated_candidates"]
            supports = [tuple(sorted(tuple(sorted(t)) for t in c["payload"]["terms"])) for c in val]
            has_true = (true is not None) and (tuple(sorted(true)) in supports)
            first_is_true = bool(val) and true is not None and supports[0] == tuple(sorted(true))
            per_seed.append({"decision": r["decision"], "validated": len(val), "proposed": r["proposed"],
                             "true_among_validated": has_true, "smallest_validated_is_true": first_is_true,
                             "first_equation": val[0]["payload"]["equation"] if val else None})
        row = {"law": name, "in_family": true is not None, "wide_forward": wide,
               "decisions": sorted({p["decision"] for p in per_seed}),
               "validated_counts": [p["validated"] for p in per_seed],
               "true_among_validated": sum(p["true_among_validated"] for p in per_seed),
               "smallest_is_true": sum(p["smallest_validated_is_true"] for p in per_seed),
               "seeds_with_any_validated": sum(p["validated"] > 0 for p in per_seed),
               "example": per_seed[0]["first_equation"]}
        rows.append(row)
        print(json.dumps(row), flush=True)

# null problems: y does not depend on x at all
nulls = []
for label, offset in (("zero-mean noise", 0.0), ("noise around 100", 100.0)):
    counts = []
    for seed in range(5):
        rng = np.random.default_rng(900 + seed)

        def sample(n):
            return rng.uniform(1, 3, size=(n, 2)), offset + rng.normal(0, 1, size=n)
        xt, yt = sample(200); xa, ya = sample(100); s1 = sample(120); s2 = sample(120); xf, yf = sample(120); xr, yr = sample(120)
        p = {"x_train": xt, "y_train": yt, "x_adjudication": xa, "y_adjudication": ya,
             "stability_splits": [{"x": s1[0], "y": s1[1]}, {"x": s2[0], "y": s2[1]}],
             "x_forward": xf, "y_forward": yf, "x_replication": xr, "y_replication": yr}
        r = run(p, max_degree=2, max_terms=2)
        counts.append({"decision": r["decision"], "validated": len(r["validated_candidates"]), "proposed": r["proposed"],
                       "example": r["validated_candidates"][-1]["payload"]["equation"] if r["validated_candidates"] else None})
    nulls.append({"null": label, "runs": counts})
    print(json.dumps(nulls[-1]), flush=True)

# fail-open check of the generic runner on non-finite numbers
holes = {}
try:
    b = S.ScientificBudget(time_limit_seconds=float("nan"))
    holes["nan_time_limit_accepted"] = True
except Exception as e:
    holes["nan_time_limit_accepted"] = False
b = S.ScientificBudget(max_memory_bytes=10, resource_limits={"gates": 5})
holes["nan_usage_violations"] = b.violations({"memory_bytes": float("nan"), "gates": float("nan")})
holes["inf_usage_violations"] = b.violations({"memory_bytes": float("inf"), "gates": float("inf")})
print(json.dumps(holes))
json.dump({"laws": rows, "nulls": nulls, "holes": holes}, open(sys.argv[2], "w"), indent=1, default=str)
