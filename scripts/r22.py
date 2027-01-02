"""Exploratory grouped Iris replication, no overlap of predictor groups per split.
Fresh split seeds reuse the same dataset. Lower root mean split MSE is better.
Run with scikit-learn and numpy. Print complete replay records to stdout.
"""
import json

import numpy as np
from sklearn.datasets import load_iris
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import SplineTransformer, StandardScaler

from r21_grouped_formula_benchmark import evaluate


def run(seed):
    reference = evaluate(seed)
    data = load_iris().data
    x, y = data[:, :3], data[:, 3]
    _, groups = np.unique(x, axis=0, return_inverse=True)
    test = np.array(reference["test_rows"])
    train = np.setdiff1d(np.arange(len(y)), test)
    if np.intersect1d(groups[test], groups[train]).size:
        raise ValueError("holdout contamination")
    spline = make_pipeline(SplineTransformer(n_knots=5, degree=3, include_bias=False),
                           StandardScaler(), Ridge(alpha=4))
    forest = RandomForestRegressor(n_estimators=100, random_state=seed)
    predictions = [model.fit(x[train], y[train]).predict(x[test])
                   for model in (spline, forest, LinearRegression())]
    # Fixed averaging rule, no weights learned from test outcomes.
    for name, pred in (("spline", predictions[0]), ("average", np.mean(predictions, axis=0))):
        reference[name] = float(np.mean((pred - y[test])**2))
    return reference


if __name__ == "__main__":
    for split in range(1000, 1050):
        print(json.dumps(run(split)), flush=True)
