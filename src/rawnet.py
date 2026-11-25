"""Third study, part D: neural architectures designed for raw examples (no features at all).

A raw row is, for each of the 5 examples, a few padded integer lists (e.g. current list and target
list), followed by a few history tokens. Both architectures share:
  * an integer encoder: learned embedding of the clipped value + a linear map of simple numeric
    side-channels (sign, log-magnitude, parity, divisibility by 3, scaled value) + position embedding;
  * ONE encoder applied to every example (weight sharing), then mean- and max-pooling over examples
    (order of examples does not matter);
  * a small head that also sees embeddings of the history tokens.
arch="deepsets":    per-example encoder is a 2-layer MLP over the concatenated token vectors (DeepCoder style).
arch="transformer": per-example encoder is a 2-layer pre-norm transformer over the tokens, so elements of
                    the current list can attend to elements of the target list.
Training: Adam + backprop (JAX), early-stopped on validation loss.
"""
import time

import numpy as np
import jax
import jax.numpy as jnp

PADV = 10 ** 6            # padding sentinel inside raw rows
R = 40                    # values are clipped to [-R, R] for the embedding table (side-channels keep magnitude)
N_EX = 5


def pad(lst, n):
    return list(lst[:n]) + [PADV] * (n - min(len(lst), n))


class RawNet:
    def __init__(self, arch, n_classes, tokens_per_example, hist_cards, d=32, hidden=256, layers=2, heads=4,
                 lr=1e-3, batch=256, max_epochs=30, patience=3, seed=0, time_limit=None):
        self.arch, self.k, self.T, self.hc = arch, n_classes, tokens_per_example, list(hist_cards)
        self.d, self.h, self.layers, self.heads = d, hidden, layers, heads
        self.lr, self.batch, self.max_epochs, self.patience, self.seed, self.time_limit = lr, batch, max_epochs, patience, seed, time_limit
        self.name = f"raw_{arch}"

    # ------------------------------------------------------------------ parameters
    def _init(self):
        rng = np.random.default_rng(self.seed)
        d, h, T = self.d, self.h, self.T

        def w(*shape, scale=None):
            s = scale if scale is not None else np.sqrt(2.0 / shape[0])
            return jnp.asarray(rng.normal(size=shape) * s, dtype=jnp.float32)
        P = {"emb": w(2 * R + 2, d, scale=0.1), "side": w(6, d, scale=0.1), "pos": w(T, d, scale=0.1),
             "hist": [w(c, 16, scale=0.1) for c in self.hc]}
        if self.arch == "deepsets":
            P["W1"], P["b1"] = w(T * d, h), jnp.zeros(h)
            P["W2"], P["b2"] = w(h, h), jnp.zeros(h)
            enc = h
        else:
            P["cls"] = w(1, d, scale=0.1)
            P["blocks"] = [{"q": w(d, d, scale=d ** -0.5), "k": w(d, d, scale=d ** -0.5), "v": w(d, d, scale=d ** -0.5),
                            "o": w(d, d, scale=d ** -0.5), "m1": w(d, 2 * d), "mb1": jnp.zeros(2 * d), "m2": w(2 * d, d),
                            "mb2": jnp.zeros(d), "g1": jnp.ones(d), "g2": jnp.ones(d)} for _ in range(self.layers)]
            P["gf"] = jnp.ones(d)
            enc = d
        P["W3"], P["b3"] = w(2 * enc + 16 * len(self.hc), h), jnp.zeros(h)
        P["W4"], P["b4"] = w(h, self.k, scale=0.01), jnp.zeros(self.k)
        return P

    # ------------------------------------------------------------------ forward
    def _forward(self, P, V, H):
        """V: (B, 5, T) raw ints with PADV; H: (B, n_hist) ints. Returns logits (B, k)."""
        padm = V == PADV
        vf = jnp.where(padm, 0, V).astype(jnp.float32)
        c = jnp.where(padm, 0, jnp.clip(V, -R, R) + R + 1)
        side = jnp.stack([jnp.sign(vf), jnp.log1p(jnp.abs(vf)) / 7.0, jnp.mod(vf, 2.0), (jnp.mod(vf, 3.0) == 0).astype(jnp.float32),
                          jnp.clip(vf / R, -1.0, 1.0), padm.astype(jnp.float32)], axis=-1)
        tok = P["emb"][c] + side @ P["side"] + P["pos"][None, None, :, :]                 # (B, 5, T, d)
        B = V.shape[0]
        if self.arch == "deepsets":
            x = tok.reshape(B, N_EX, -1)
            x = jax.nn.relu(x @ P["W1"] + P["b1"])
            e = jax.nn.relu(x @ P["W2"] + P["b2"])                                        # (B, 5, h)
        else:
            d, nh = self.d, self.heads
            x = tok.reshape(B * N_EX, self.T, d)
            x = jnp.concatenate([jnp.broadcast_to(P["cls"], (B * N_EX, 1, d)), x], axis=1)
            mask = jnp.concatenate([jnp.zeros((B * N_EX, 1), bool), padm.reshape(B * N_EX, self.T)], axis=1)
            bias = jnp.where(mask, -1e9, 0.0)[:, None, None, :]

            def ln(z, g):
                return g * (z - z.mean(-1, keepdims=True)) / jnp.sqrt(z.var(-1, keepdims=True) + 1e-5)
            for blk in P["blocks"]:
                z = ln(x, blk["g1"])
                S = z.shape[1]
                q = (z @ blk["q"]).reshape(-1, S, nh, d // nh).transpose(0, 2, 1, 3)
                k = (z @ blk["k"]).reshape(-1, S, nh, d // nh).transpose(0, 2, 1, 3)
                v = (z @ blk["v"]).reshape(-1, S, nh, d // nh).transpose(0, 2, 1, 3)
                a = jax.nn.softmax(q @ k.transpose(0, 1, 3, 2) / jnp.sqrt(d / nh) + bias, axis=-1)
                x = x + (a @ v).transpose(0, 2, 1, 3).reshape(-1, S, d) @ blk["o"]
                z = ln(x, blk["g2"])
                x = x + jax.nn.relu(z @ blk["m1"] + blk["mb1"]) @ blk["m2"] + blk["mb2"]
            e = ln(x[:, 0, :], P["gf"]).reshape(B, N_EX, d)
        pooled = jnp.concatenate([e.mean(1), e.max(1)] + [P["hist"][i][H[:, i]] for i in range(len(self.hc))], axis=-1)
        return jax.nn.relu(pooled @ P["W3"] + P["b3"]) @ P["W4"] + P["b4"]

    # ------------------------------------------------------------------ training
    def fit(self, X, y, Xv, yv, cards=None):
        t0 = time.time()
        nV = N_EX * self.T
        split = lambda A: (jnp.asarray(A[:, :nV].reshape(-1, N_EX, self.T), dtype=jnp.int32), jnp.asarray(A[:, nV:], dtype=jnp.int32))
        P = self._init()

        def loss_fn(P, V, H, Y):
            lg = self._forward(P, V, H)
            return -jnp.mean(jax.nn.log_softmax(lg)[jnp.arange(Y.shape[0]), Y])

        @jax.jit
        def step(P, m, v, t, V, H, Y):
            l, g = jax.value_and_grad(loss_fn)(P, V, H, Y)
            m = jax.tree_util.tree_map(lambda a, b: 0.9 * a + 0.1 * b, m, g)
            v = jax.tree_util.tree_map(lambda a, b: 0.999 * a + 0.001 * b * b, v, g)
            lr = self.lr * jnp.minimum(1.0, t / 200.0)
            P = jax.tree_util.tree_map(lambda p, a, b: p - lr * (a / (1 - 0.9 ** t)) / (jnp.sqrt(b / (1 - 0.999 ** t)) + 1e-8), P, m, v)
            return P, m, v, l
        self._logits = jax.jit(lambda P, V, H: self._forward(P, V, H))
        eval_loss = jax.jit(loss_fn)
        m = jax.tree_util.tree_map(jnp.zeros_like, P)
        v = jax.tree_util.tree_map(jnp.zeros_like, P)
        Vv, Hv = split(Xv)
        Yv = jnp.asarray(yv, dtype=jnp.int32)
        rng = np.random.default_rng(self.seed)
        n, bs = len(y), self.batch
        best, bad, bestP, t, self.hist = np.inf, 0, P, 0, []
        for ep in range(self.max_epochs):
            perm = rng.permutation(n)
            for i in range(0, n - bs + 1, bs):
                idx = perm[i:i + bs]
                t += 1
                Vb, Hb = split(X[idx])
                P, m, v, _ = step(P, m, v, float(t), Vb, Hb, jnp.asarray(y[idx], dtype=jnp.int32))
            va = float(np.mean([float(eval_loss(P, Vv[i:i + 2000], Hv[i:i + 2000], Yv[i:i + 2000])) for i in range(0, len(yv), 2000)]))
            self.hist.append((ep, va, time.time() - t0))
            if va < best - 1e-4:
                best, bad, bestP = va, 0, P
            else:
                bad += 1
                if bad >= self.patience:
                    break
            if self.time_limit and time.time() - t0 > self.time_limit:
                break
        self.P = bestP
        self.n_params = int(sum(np.prod(a.shape) for a in jax.tree_util.tree_leaves(bestP)))
        return self

    def p(self, row):
        row = np.asarray(row)
        nV = N_EX * self.T
        lg = np.asarray(self._logits(self.P, jnp.asarray(row[:nV].reshape(1, N_EX, self.T), dtype=jnp.int32),
                                     jnp.asarray(row[nV:][None, :], dtype=jnp.int32)))[0].astype(np.float64)
        lg -= lg.max()
        e = np.exp(lg)
        return e / e.sum()
