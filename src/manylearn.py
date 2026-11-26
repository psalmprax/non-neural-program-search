"""Sixth study: policies over many operations.

Every policy maps a search row (situation features, previous operation, depth) to a probability
vector over the K operations of the language. They differ in how an operation is represented:

  PerOpTrees   one set of boosted trees per operation (LightGBM multiclass): an operation is a class
               number, nothing is shared between operations at the output
  RankTrees    ONE set of boosted trees scoring (situation, operation) pairs; the operation enters as
               its behaviour description plus its id
  TwoTower     score(situation, op) = s(situation) . W . o(op)
               encoder "tt":  s and o are tensor trains (matrix product states): every feature value
                              selects a matrix, the matrices are multiplied along the train, the vector
                              is renormalised after each step; trained by Adam on the softmax loss
               encoder "mlp": s and o are 2-layer ReLU networks on one-hot inputs (neural baseline)
               op inputs "id": the operation id only (a free vector per operation = a plain output layer)
               op inputs "desc": its behaviour description plus its id

`trained` is the set of operation ids that may appear in training. Operations outside it (held out for
the cold-start test) get no training signal of their own; per-operation models give them probability 0,
description-based models score them from their description.
"""
import time

import numpy as np


def _softmax(z):
    z = z - z.max()
    e = np.exp(z)
    return e / e.sum()


class PerOpTrees:
    name = "per-op trees"

    def __init__(self, K, trained, rounds=300, lr=0.1, leaves=31, seed=0):
        self.K, self.trained, self.rounds, self.lr, self.leaves, self.seed = K, sorted(trained), rounds, lr, leaves, seed

    def fit(self, X, y, Xv, yv, **kw):
        import lightgbm as lgb
        t0 = time.time()
        self.cls = np.array(self.trained)
        inv = {c: i for i, c in enumerate(self.cls)}
        yy, yyv = np.array([inv[c] for c in y]), np.array([inv[c] for c in yv])
        miss = [i for i in range(len(self.cls)) if i not in set(yy.tolist())]
        if miss:
            X, yy = np.vstack([X, np.repeat(X[:1], len(miss), 0)]), np.concatenate([yy, miss])
        cat = list(range(X.shape[1]))
        dtr = lgb.Dataset(X, yy, categorical_feature=cat, free_raw_data=False)
        dva = lgb.Dataset(Xv, yyv, categorical_feature=cat, reference=dtr)
        self.bst = lgb.train(dict(objective="multiclass", num_class=len(self.cls), learning_rate=self.lr, num_leaves=self.leaves,
                                  min_data_in_leaf=5, feature_fraction=0.8, bagging_fraction=0.8, bagging_freq=1, lambda_l2=1.0,
                                  cat_smooth=5, min_data_per_group=5, verbose=-1, num_threads=1, seed=self.seed),
                             dtr, num_boost_round=self.rounds, valid_sets=[dva], callbacks=[lgb.early_stopping(20, verbose=False)])
        self.best_it = self.bst.best_iteration
        self.fit_s = time.time() - t0
        return self

    def p(self, row):
        q = self.bst.predict(np.asarray(row, dtype=np.float64)[None, :], num_iteration=self.best_it)[0]
        out = np.zeros(self.K)
        out[self.cls] = q
        return out


class RankTrees:
    name = "ranking trees"

    def __init__(self, K, trained, D, n_neg=11, rounds=600, lr=0.1, leaves=63, seed=0):
        self.K, self.trained, self.D, self.n_neg = K, np.array(sorted(trained)), D.astype(np.float32), n_neg
        self.rounds, self.lr, self.leaves, self.seed = rounds, lr, leaves, seed

    def _pairs(self, X, y, rng):
        n = len(y)
        neg = np.empty((n, self.n_neg), dtype=np.int64)
        for i in range(n):
            c = rng.choice(self.trained, self.n_neg + 1, replace=False)
            c = c[c != y[i]][: self.n_neg]
            neg[i] = c
        ops = np.concatenate([y[:, None], neg], axis=1).reshape(-1)
        S = np.repeat(X.astype(np.float32), self.n_neg + 1, axis=0)
        A = np.concatenate([S, self.D[ops], ops[:, None].astype(np.float32)], axis=1)
        lab = np.tile(np.r_[1.0, np.zeros(self.n_neg)], n)
        return A, lab

    def fit(self, X, y, Xv, yv, **kw):
        import lightgbm as lgb
        t0 = time.time()
        rng = np.random.default_rng(self.seed)
        A, lab = self._pairs(X, y, rng)
        Av, labv = self._pairs(Xv, yv, rng)
        cat = list(range(A.shape[1]))
        dtr = lgb.Dataset(A, lab, categorical_feature=cat, free_raw_data=True)
        dva = lgb.Dataset(Av, labv, categorical_feature=cat, reference=dtr)
        self.bst = lgb.train(dict(objective="binary", learning_rate=self.lr, num_leaves=self.leaves, min_data_in_leaf=20,
                                  feature_fraction=0.8, bagging_fraction=0.8, bagging_freq=1, lambda_l2=1.0, cat_smooth=5,
                                  min_data_per_group=5, max_cat_to_onehot=4, verbose=-1, num_threads=1, seed=self.seed),
                             dtr, num_boost_round=self.rounds, valid_sets=[dva], callbacks=[lgb.early_stopping(30, verbose=False)])
        self.best_it = self.bst.best_iteration
        self.ops_block = np.concatenate([self.D, np.arange(self.K, dtype=np.float32)[:, None]], axis=1)
        self.fit_s = time.time() - t0
        self.rows = int(len(lab))
        return self

    def p(self, row):
        S = np.repeat(np.asarray(row, dtype=np.float32)[None, :], self.K, axis=0)
        z = self.bst.predict(np.concatenate([S, self.ops_block], axis=1), num_iteration=self.best_it, raw_score=True)
        return _softmax(z.astype(np.float64))


class TwoTower:
    def __init__(self, K, trained, sit_cards, D=None, D_cards=None, encoder="tt", op_inputs="desc", r=16, hidden=256, d=64,
                 lr=None, batch=512, max_epochs=60, patience=4, seed=0, norm=1, init=0.05, iddrop=0.0):
        self.K, self.trained, self.encoder, self.op_inputs = K, np.array(sorted(trained)), encoder, op_inputs
        self.sit_cards, self.r, self.hidden, self.d = list(sit_cards), r, hidden, d
        self.lr = lr or (3e-3 if encoder == "tt" else 1e-3)
        self.batch, self.max_epochs, self.patience, self.seed = batch, max_epochs, patience, seed
        self.norm, self.init, self.iddrop = norm, init, iddrop
        ids = np.arange(K)[:, None]
        if op_inputs == "desc":
            # with id dropout the id column gets one extra value, K = "unknown operation"
            self.O, self.op_cards = np.concatenate([D, ids], axis=1), list(D_cards) + [K + (1 if iddrop > 0 else 0)]
        else:
            self.O, self.op_cards = ids, [K]
        self.name = f"{'tensor train' if encoder == 'tt' else 'neural net'} ({'description + id' if op_inputs == 'desc' else 'id only'})"

    @staticmethod
    def _offsets(cards):
        return np.concatenate([[0], np.cumsum(cards)[:-1]]).astype(np.int32)

    def _init(self, key):
        import jax
        import jax.numpy as jnp
        ks = jax.random.split(key, 12)
        ns, no = int(sum(self.sit_cards)), int(sum(self.op_cards))
        if self.encoder == "tt":
            r = self.r
            return {"As": self.init * jax.random.normal(ks[0], (ns, r, r)), "Ao": self.init * jax.random.normal(ks[1], (no, r, r)),
                    "W": jnp.eye(r) * 4.0 + 0.1 * jax.random.normal(ks[2], (r, r))}
        H, d = self.hidden, self.d

        def mlp(k1, k2, k3, n):
            return {"E": jax.random.normal(k1, (n, H)) * 0.05, "b1": jnp.zeros(H), "W2": jax.random.normal(k2, (H, H)) * (2 / H) ** 0.5,
                    "b2": jnp.zeros(H), "W3": jax.random.normal(k3, (H, d)) * (1 / H) ** 0.5, "b3": jnp.zeros(d)}
        return {"s": mlp(ks[0], ks[1], ks[2], ns), "o": mlp(ks[3], ks[4], ks[5], no)}

    def _encode(self, P, idx, which):
        import jax
        import jax.numpy as jnp
        if self.encoder == "tt":
            A = P["As"] if which == "s" else P["Ao"]
            r = self.r
            v0 = jnp.ones((idx.shape[0], r)) / jnp.sqrt(r)

            def step(v, a):
                v = v + jnp.einsum("br,brs->bs", v, A[a])
                if self.norm:
                    v = v / (jnp.linalg.norm(v, axis=1, keepdims=True) + 1e-9)
                return v, None
            v, _ = jax.lax.scan(step, v0, idx.T)
            return v
        M = P[which]
        h = jax.nn.relu(M["E"][idx].sum(1) + M["b1"])
        h = jax.nn.relu(h @ M["W2"] + M["b2"])
        return h @ M["W3"] + M["b3"]

    def _logits(self, P, sidx, oidx):
        s, o = self._encode(P, sidx, "s"), self._encode(P, oidx, "o")
        if self.encoder == "tt":
            s = s @ P["W"]
        return s @ o.T

    def fit(self, X, y, Xv, yv, **kw):
        import jax
        import jax.numpy as jnp
        t0 = time.time()
        so, oo = self._offsets(self.sit_cards), self._offsets(self.op_cards)
        Xs, Xvs = (X + so).astype(np.int32), (Xv + so).astype(np.int32)
        O_np = (self.O + oo).astype(np.int32)
        if self.iddrop > 0:
            unk = int(oo[-1] + self.K)
            untrained = np.setdiff1d(np.arange(self.K), self.trained)
            O_np[untrained, -1] = unk                    # operations without training data are "unknown"
        Oi = jnp.asarray(O_np)
        mask = np.full(self.K, -1e9, dtype=np.float32)
        mask[self.trained] = 0.0
        mask = jnp.asarray(mask)
        P = self._init(jax.random.PRNGKey(self.seed))

        def loss_fn(P, S, Y, Ob):
            lg = self._logits(P, S, Ob) + mask
            return -jnp.mean(jax.nn.log_softmax(lg)[jnp.arange(Y.shape[0]), Y])

        @jax.jit
        def step(P, m, v, t, S, Y, Ob):
            l, g = jax.value_and_grad(loss_fn)(P, S, Y, Ob)
            m = jax.tree_util.tree_map(lambda a, b: 0.9 * a + 0.1 * b, m, g)
            v = jax.tree_util.tree_map(lambda a, b: 0.999 * a + 0.001 * b * b, v, g)
            lr = self.lr * jnp.minimum(1.0, t / 200.0)
            P = jax.tree_util.tree_map(lambda p, a, b: p - lr * (a / (1 - 0.9 ** t)) / (jnp.sqrt(b / (1 - 0.999 ** t)) + 1e-8), P, m, v)
            return P, m, v, l
        eval_loss = jax.jit(loss_fn)
        m = jax.tree_util.tree_map(jnp.zeros_like, P)
        v = jax.tree_util.tree_map(jnp.zeros_like, P)
        rng = np.random.default_rng(self.seed)
        n, bs = len(y), self.batch
        best, bad, bestP, t, self.hist = np.inf, 0, P, 0, []
        for ep in range(self.max_epochs):
            perm = rng.permutation(n)
            for i in range(0, n - bs + 1, bs):
                idx = perm[i:i + bs]
                t += 1
                if self.iddrop > 0:                      # id dropout: some operations must be scored from their description alone
                    Ob = O_np.copy()
                    Ob[rng.random(self.K) < self.iddrop, -1] = unk
                    Ob = jnp.asarray(Ob)
                else:
                    Ob = Oi
                P, m, v, _ = step(P, m, v, float(t), jnp.asarray(Xs[idx]), jnp.asarray(y[idx], dtype=jnp.int32), Ob)
            va = float(np.mean([float(eval_loss(P, jnp.asarray(Xvs[i:i + 2048]), jnp.asarray(yv[i:i + 2048], dtype=jnp.int32), Oi))
                                for i in range(0, len(yv), 2048)]))
            self.hist.append((ep, va, time.time() - t0))
            if va < best - 1e-4:
                best, bad, bestP = va, 0, P
            else:
                bad += 1
                if bad >= self.patience:
                    break
        self.P = bestP
        o = self._encode(bestP, Oi, "o")
        self.U = np.asarray(o.T, dtype=np.float64)                    # (d, K): operation tower, computed once
        self.Wm = np.asarray(bestP["W"], dtype=np.float64) if self.encoder == "tt" else None
        self._s = jax.jit(lambda P, S: self._encode(P, S, "s"))
        self.so = so
        self.n_params = int(sum(np.prod(a.shape) for a in jax.tree_util.tree_leaves(bestP)))
        self.fit_s = time.time() - t0
        return self

    def p(self, row):
        import jax.numpy as jnp
        s = np.asarray(self._s(self.P, jnp.asarray((np.asarray(row) + self.so)[None, :].astype(np.int32))), dtype=np.float64)[0]
        if self.Wm is not None:
            s = s @ self.Wm
        return _softmax(s @ self.U)


class Match:
    """No training at all. The situation row describes the transformation still needed (state -> target);
    an operation's description describes the transformation it performs (battery -> op(battery)), in the
    SAME feature language. Score each operation by how well the two agree: every feature on which they
    agree adds -log(share of operations with that description value), so rare agreements count more.
    p(op) is proportional to exp(beta * mean agreement over the batteries)."""
    name = "description matching (no training)"

    def __init__(self, lang, n_sit, beta=1.0, n_batteries=3, featurize=None):
        import random as _r
        import manyops as Mo
        featurize = featurize or Mo.situation
        rng = _r.Random(777)
        bats = [[[rng.randint(-9, 9) for _ in range(rng.randint(6, 9))] for _ in range(5)] for _ in range(n_batteries)]
        self.R = np.array([[featurize(b, [f(x) for x in b]) for b in bats] for f in lang.funcs], dtype=np.int64)   # K x nb x n_sit
        K, nb, nf = self.R.shape
        self.W = np.zeros((K, nb, nf))
        for j in range(nf):
            for b in range(nb):
                vals, cnt = np.unique(self.R[:, b, j], return_counts=True)
                share = dict(zip(vals.tolist(), (cnt / K).tolist()))
                self.W[:, b, j] = [-np.log(share[v]) for v in self.R[:, b, j].tolist()]
        self.n_sit, self.beta, self.fit_s = n_sit, beta, 0.0

    def fit(self, *a, **kw):
        return self

    def p(self, row):
        s = np.asarray(row[: self.n_sit])
        score = ((self.R == s[None, None, :]) * self.W).sum(2).mean(1)
        return _softmax(self.beta * score)


class Mix:
    """Hybrid guide. mode "mix": (1 - lam) * p_a + lam * p_b (a mixture: either expert can propose).
    mode "prod": p_a * p_b ** lam, renormalised (a product: both must agree)."""

    def __init__(self, a, b, lam, mode="mix", name=None):
        self.a, self.b, self.lam, self.mode = a, b, lam, mode
        self.name = name or f"{getattr(a, 'name', 'a')} {mode} {getattr(b, 'name', 'b')} ({lam})"
        self.fit_s = getattr(a, "fit_s", 0.0) + getattr(b, "fit_s", 0.0)

    def p(self, row):
        pa, pb = self.a.p(row), self.b.p(row)
        if self.mode == "mix":
            return (1 - self.lam) * pa + self.lam * pb
        q = pa * np.power(np.maximum(pb, 1e-300), self.lam)
        return q / q.sum()


class Cols:
    """Feeds a guide only some columns of the search row (when several guides with different inputs are combined)."""

    def __init__(self, guide, idx):
        self.g, self.idx = guide, np.asarray(idx)
        self.name, self.fit_s = getattr(guide, "name", "guide"), getattr(guide, "fit_s", 0.0)

    def p(self, row):
        return self.g.p(tuple(np.asarray(row)[self.idx]))
