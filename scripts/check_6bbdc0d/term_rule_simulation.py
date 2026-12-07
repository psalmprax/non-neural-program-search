"""How often a term that does nothing passes the rule that every term must help, by sample size.

Usage: term_rule_simulation.py SRC OUT.json

Model: y = 1 + 2*x1 + noise. The candidate has x1 and x2, where x2 has nothing to do with y. It is
fitted on a training split. The rule compares its error on a held-out split with the error of the
model without x2 (refitted on the training split) and says that x2 helps when leaving it out is
worse by more than 5%. Counted over 200,000 trials per row: how often x2 helps on one held-out
split, and how often on three independent ones (the adjudication split and two stability splits).

The count is done with array arithmetic; the first 2,000 trials of every row are also put through
scientific_search.term_support from SRC and must give the same answers.
"""
import sys, json
import numpy as np
sys.path.insert(0, sys.argv[1])
from scientific_search import term_support
rng = np.random.default_rng(12345)
TRIALS, CHECKED = 200_000, 2_000


def run(n_train, n_held, heavy=False):
    def draw(n):
        x1 = rng.normal(size=(TRIALS, n))
        x2 = rng.standard_t(3, size=(TRIALS, n)) if heavy else rng.normal(size=(TRIALS, n))
        return x1, x2, 1 + 2 * x1 + 0.1 * rng.normal(size=(TRIALS, n))

    def fit(design, y):
        return np.linalg.solve(np.einsum("tni,tnj->tij", design, design),
                               np.einsum("tni,tn->ti", design, y)[..., None])[..., 0]

    x1, x2, y = draw(n_train)
    full = fit(np.stack([np.ones_like(x1), x1, x2], axis=2), y)
    reduced = fit(np.stack([np.ones_like(x1), x1], axis=2), y)
    passes = []
    for _ in range(3):
        h1, h2, hy = draw(n_held)
        with_x2 = full[:, 0:1] + full[:, 1:2] * h1 + full[:, 2:3] * h2
        without_x2 = reduced[:, 0:1] + reduced[:, 1:2] * h1
        rmse_with = np.sqrt(np.mean((hy - with_x2) ** 2, axis=1))
        rmse_without = np.sqrt(np.mean((hy - without_x2) ** 2, axis=1))
        helps = rmse_without > rmse_with * 1.05
        for trial in range(CHECKED):
            redundant, _ = term_support(hy[trial], with_x2[trial], [("x2", without_x2[trial])], gain=0.05)
            assert (redundant == []) == bool(helps[trial]), "the simulation and term_support disagree"
        passes.append(helps)
    return {"training_samples": n_train, "held_out_samples_per_split": n_held,
            "do_nothing_term": "heavy-tailed (Student t, 3 d.f.)" if heavy else "normal",
            "share_passing_one_split": float(np.mean(passes[0])),
            "share_passing_three_splits": float(np.mean(passes[0] & passes[1] & passes[2])),
            "trials": TRIALS, "trials_also_checked_against_term_support": 3 * CHECKED}


rows = [run(30, 15), run(60, 30), run(60, 30, heavy=True), run(100, 50), run(200, 100), run(200, 100, heavy=True)]
for row in rows:
    print(json.dumps(row), flush=True)
json.dump(rows, open(sys.argv[2], "w"), indent=1)
