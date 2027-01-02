"""Exploratory Iris petal-width prediction from three measured lengths/widths.
Run with scikit-learn and numpy. Hold out 30 distinct predictor groups in each fixed split.
No species labels, no causal or novelty claim. Scores across splits overlap.
"""
from itertools import combinations_with_replacement
import json

import numpy as np
from sklearn.datasets import load_iris
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor


def evaluate(seed):
    x = load_iris().data
    _, group = np.unique(x[:, :3], axis=0, return_inverse=True)
    perm = np.random.default_rng(seed).permutation(group.max() + 1)
    train, valid, test = [np.flatnonzero(np.isin(group, part))
                          for part in np.split(perm, [-60, -30])]
    features, y = x[:, :3], x[:, 3]
    powers = [p for d in (1, 2) for p in combinations_with_replacement(range(3), d)]
    basis = np.column_stack([features[:, p].prod(axis=1) for p in powers])

    def mse(pred, idx):
        return float(np.mean((pred - y[idx]) ** 2))

    # Grow a formula one term at a time. Only validation ranks the path.
    path = []
    terms = ()
    for _ in range(5):
        options = []
        for j in range(len(powers)):
            if j in terms:
                continue
            cols = terms + (j,)
            z = basis[:, cols]
            fit = LinearRegression().fit(z[train], y[train])
            options.append((mse(fit.predict(z[valid]), valid), cols))
        score, terms = min(options)
        path.append((score, terms))
    chosen = min(path)[1]
    pool = np.concatenate((train, valid))
    results = {}
    for name, z, estimator in [
        ("formula", basis[:, chosen], LinearRegression()),
        ("linear", features, LinearRegression()),
        ("forest", features, RandomForestRegressor(n_estimators=100, random_state=seed)),
    ]:
        estimator.fit(z[pool], y[pool])
        results[name] = mse(estimator.predict(z[test]), test)
        if name == "formula":
            results["terms"] = [powers[i] for i in chosen]
            results["coefficients"] = estimator.coef_.tolist()
            results["intercept"] = float(estimator.intercept_)
    results["test_rows"] = test.tolist()
    results["seed"] = seed
    return results


if __name__ == "__main__":
    for split in range(21, 41):
        print(json.dumps(evaluate(split)))
