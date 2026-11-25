"""Learners with an arbitrary number of classes (the second-study classes were tied to the list DSL).
All expose fit(X, y, Xv, yv, cards) and p(row) -> probability vector of length n_classes."""
import warnings

import numpy as np

from lab import OneHot, _softmax

EPS = 0.02


class BlindK:
    name = "blind"

    def __init__(self, n_classes):
        self.k = n_classes

    def fit(self, *a):
        return self

    def p(self, row):
        return np.full(self.k, 1.0 / self.k)


class NaiveBayesK:
    name = "naive_bayes"

    def __init__(self, n_classes, alpha=0.2):
        self.k, self.alpha = n_classes, alpha

    def fit(self, X, y, Xv, yv, cards):
        self.oh = OneHot(cards)
        C = np.zeros((self.oh.dim, self.k))
        for j in range(X.shape[1]):
            np.add.at(C, (self.oh.off[j] + X[:, j], y), 1.0)
        cls = np.bincount(y, minlength=self.k).astype(float)
        seg = np.repeat(np.arange(len(cards)), cards)
        self.T = np.log((C + self.alpha) / (cls[None, :] + self.alpha * np.array(cards)[seg][:, None]))
        self.prior = np.log((cls + 1.0) / (cls.sum() + self.k))
        return self

    def p(self, row):
        return _softmax(self.prior + self.T[self.oh.off + np.asarray(row)].sum(0))


class BoostedK:
    """LightGBM multiclass. Columns before `numeric` are treated as numbers, the rest as categories."""
    name = "boosted_trees"

    def __init__(self, n_classes, numeric=0, rounds=400, leaves=31, lr=0.1, feature_fraction=0.8, seed=0):
        self.k, self.numeric, self.rounds, self.leaves, self.lr, self.ff, self.seed = n_classes, numeric, rounds, leaves, lr, feature_fraction, seed

    def fit(self, X, y, Xv, yv, cards=None):
        import lightgbm as lgb
        cat = list(range(self.numeric, X.shape[1]))
        miss = [c for c in range(self.k) if c not in set(y.tolist())]
        if miss:
            X = np.vstack([X, np.repeat(X[:1], len(miss), 0)])
            y = np.concatenate([y, miss])
        dtr = lgb.Dataset(X, y, categorical_feature=cat, free_raw_data=False)
        dva = lgb.Dataset(Xv, yv, categorical_feature=cat, reference=dtr)
        params = dict(objective="multiclass", num_class=self.k, learning_rate=self.lr, num_leaves=self.leaves,
                      min_data_in_leaf=5, feature_fraction=self.ff, bagging_fraction=0.8, bagging_freq=1,
                      lambda_l2=1.0, cat_smooth=5, min_data_per_group=5, verbose=-1, num_threads=1, seed=self.seed)
        self.bst = lgb.train(params, dtr, num_boost_round=self.rounds, valid_sets=[dva],
                             callbacks=[lgb.early_stopping(25, verbose=False)])
        self.best_it = self.bst.best_iteration
        return self

    def p(self, row):
        return self.bst.predict(np.asarray(row, dtype=np.float64)[None, :], num_iteration=self.best_it)[0]


class NeuralK:
    """2x256 ReLU MLP on one-hot inputs, Adam + backprop, early-stopped on validation log-loss."""
    name = "neural_mlp"

    def __init__(self, n_classes, hidden=(256, 256), seed=0, max_epochs=60, patience=5):
        self.k, self.hidden, self.seed, self.max_epochs, self.patience = n_classes, hidden, seed, max_epochs, patience

    def fit(self, X, y, Xv, yv, cards):
        from sklearn.neural_network import MLPClassifier
        self.oh = OneHot(cards)
        A, Av = self.oh.matrix(X), self.oh.matrix(Xv)
        clf = MLPClassifier(hidden_layer_sizes=self.hidden, batch_size=256, learning_rate_init=1e-3, random_state=self.seed)
        best, bad, bw = np.inf, 0, None
        for _ in range(self.max_epochs):
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                clf.partial_fit(A, y, classes=np.arange(self.k))
            P = clf.predict_proba(Av)
            va = -np.mean(np.log(P[np.arange(len(yv)), yv] + 1e-12))
            if va < best - 1e-4:
                best, bad = va, 0
                bw = ([w.astype(np.float64) for w in clf.coefs_], [b.astype(np.float64) for b in clf.intercepts_])
            else:
                bad += 1
                if bad >= self.patience:
                    break
        self.W, self.b = bw
        return self

    def p(self, row):
        h = np.maximum(self.b[0] + self.W[0][self.oh.off + np.asarray(row)].sum(0), 0.0)
        for W, b in zip(self.W[1:-1], self.b[1:-1]):
            h = np.maximum(h @ W + b, 0.0)
        return _softmax(h @ self.W[-1] + self.b[-1])


def nll_rows_k(model, X, y, k):
    cache, tot = {}, 0.0
    for r, c in zip(map(tuple, X), y):
        if r not in cache:
            cache[r] = model.p(r)
        tot -= np.log((1 - EPS) * cache[r][c] + EPS / k)
    return tot / len(y)
