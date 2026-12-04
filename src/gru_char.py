"""A small recurrent network (GRU) for long symbol streams, trained on a CPU for a fixed time budget (JAX).
The neural reference of study 18. Streams are integer arrays with -1 at boundaries; the state is reset there
and otherwise carried through the whole stream when scoring."""
import time

import numpy as np


def _model(V, H, E, seed):
    import jax
    import jax.numpy as jnp
    k = jax.random.split(jax.random.PRNGKey(seed), 6)
    s = lambda key, a, b: jax.random.normal(key, (a, b)) / np.sqrt(a)
    return {"emb": jax.random.normal(k[0], (V + 1, E)) * 0.1, "Wz": s(k[1], E + H, H), "Wr": s(k[2], E + H, H), "Wn": s(k[3], E + H, H),
            "bz": jnp.zeros(H), "br": jnp.zeros(H), "bn": jnp.zeros(H), "Wo": s(k[4], H, V), "bo": jnp.zeros(V)}


def _fns(V):
    import jax
    import jax.numpy as jnp
    BOS = V

    def run(P, h0, X, want_hit=False):                         # X: (B, T + 1) tokens; returns per-step log-probs (T, B), mask, final state
        def f(h, xy):
            x, y = xy
            e = P["emb"][x]
            h = jnp.where((x == BOS)[:, None], 0.0, h)
            eh = jnp.concatenate([e, h], -1)
            z, r = jax.nn.sigmoid(eh @ P["Wz"] + P["bz"]), jax.nn.sigmoid(eh @ P["Wr"] + P["br"])
            h = (1 - z) * h + z * jnp.tanh(jnp.concatenate([e, r * h], -1) @ P["Wn"] + P["bn"])
            lp = jax.nn.log_softmax(h @ P["Wo"] + P["bo"])
            m = y != BOS
            return h, (jnp.take_along_axis(lp, jnp.minimum(y, V - 1)[:, None], 1)[:, 0] * m, (jnp.argmax(lp, -1) == y) if want_hit else m)
        h, (ll, m) = jax.lax.scan(f, h0, (X[:, :-1].T, X[:, 1:].T))
        return ll, m, h

    def loss(P, X):
        ll, m, _ = run(P, jnp.zeros((X.shape[0], P["bz"].shape[0])), X)
        return -jnp.sum(ll) / jnp.maximum(jnp.sum(m), 1)
    return jax.jit(run, static_argnames="want_hit"), loss


def train(train, val, V, H=256, E=64, T=128, B=64, lr=2e-3, budget_s=1200, seed=0, log=print, val_fn=None, n_val=12):
    """Adam with gradient clipping and a cosine decay over a fixed budget of TRAINING seconds (validation passes are not
    counted). The checkpoint with the best validation loss is returned. val_fn(P, run) -> mean nats, if the validation
    is not simply a stream to score from its start."""
    import jax
    import jax.numpy as jnp
    Xtr = np.where(train < 0, V, train).astype(np.int32)
    P = _model(V, H, E, seed)
    run, loss = _fns(V)
    b1, b2 = 0.9, 0.999
    if val_fn is None:
        val_fn = lambda P, run: score(P, val, V, run=run)[1]

    @jax.jit
    def step(P, m, v, t, lr_t, X):
        l, g = jax.value_and_grad(loss)(P, X)
        gn = jnp.sqrt(sum(jnp.sum(x * x) for x in jax.tree_util.tree_leaves(g)))
        g = jax.tree_util.tree_map(lambda x: x * jnp.minimum(1.0, 1.0 / (gn + 1e-9)), g)       # clip the gradient norm at 1
        m = jax.tree_util.tree_map(lambda a, b: b1 * a + (1 - b1) * b, m, g)
        v = jax.tree_util.tree_map(lambda a, b: b2 * a + (1 - b2) * b * b, v, g)
        P = jax.tree_util.tree_map(lambda p, a, b: p - lr_t * (a / (1 - b1 ** t)) / (jnp.sqrt(b / (1 - b2 ** t)) + 1e-8), P, m, v)
        return P, m, v, l
    m = jax.tree_util.tree_map(jnp.zeros_like, P)
    v = jax.tree_util.tree_map(jnp.zeros_like, P)
    rng = np.random.default_rng(seed)
    batch = lambda: jnp.asarray(np.stack([Xtr[i:i + T + 1] for i in rng.integers(0, len(Xtr) - T - 1, B)]))
    P, m, v, l = step(P, m, v, 1.0, lr, batch())                # compile
    float(l)
    best, bestP, hist, t, used, next_val, t0 = np.inf, P, [], 1, 0.0, 1, time.time()
    while used < budget_s:
        t += 1
        t1 = time.time()
        lr_t = lr * (0.05 + 0.95 * 0.5 * (1 + np.cos(np.pi * min(1.0, used / budget_s))))
        P, m, v, l = step(P, m, v, float(t), lr_t, batch())
        l = float(l)                                            # wait for the step: JAX dispatches asynchronously, also on a CPU
        used += time.time() - t1
        if used >= budget_s * next_val / n_val:
            next_val += 1
            vl = float(val_fn(P, run))
            hist.append((t, l, vl, used))
            log(f"#   gru step {t}: train {l/np.log(2):.3f} bits, validation {vl/np.log(2):.3f} bits, {used:.0f}s of training, {time.time()-t0:.0f}s in all")
            if vl < best:
                best, bestP = vl, P
    return jax.tree_util.tree_map(np.asarray, bestP), {"steps": t, "symbols_seen": t * B * T, "ms_per_step": used / t * 1000, "history": hist,
                                                      "train_seconds": used, "seconds": time.time() - t0, "H": H, "E": E, "T": T, "B": B,
                                                      "n_params": int(sum(np.prod(x.shape) for x in jax.tree_util.tree_leaves(P)))}


def score(P, stream, V, run=None, chunk=2048, top1=False):
    """Nats for every symbol of the stream, with the state carried from the start (reset at boundaries).
    Returns (per-symbol nats, mean nats per symbol); with top1=True the first is replaced by (nats, most probable
    symbol was right)."""
    import jax.numpy as jnp
    if run is None:
        run, _ = _fns(V)
    P = {k: jnp.asarray(v) for k, v in P.items()}
    X = np.where(stream < 0, V, stream).astype(np.int32)
    if X[0] != V:
        X = np.concatenate([[V], X])
        shift = 1
    else:
        shift = 0
    n = len(X) - 1
    pad = (-n) % chunk
    Xp = np.concatenate([X, np.full(pad, V, dtype=np.int32)])
    out, hit = np.zeros(len(Xp)), np.zeros(len(Xp), dtype=bool)
    h = jnp.zeros((1, P["bz"].shape[0]))
    for i in range(0, n + pad, chunk):
        ll, m, h = run(P, h, jnp.asarray(Xp[None, i:i + chunk + 1]), want_hit=top1)
        out[i + 1:i + 1 + chunk] = -np.asarray(ll)[:, 0]
        if top1:
            hit[i + 1:i + 1 + chunk] = np.asarray(m)[:, 0]
    out, hit = out[shift:shift + len(stream)], hit[shift:shift + len(stream)]
    real = stream >= 0
    mean = float(out[real].sum() / max(real.sum(), 1))
    return ((out, hit & real), mean) if top1 else (out, mean)


def predict_probs(P, stream, V, chunk=2048):
    """Full V-way predictive next-symbol probability distribution for every position in `stream` (shape (len, V),
    float32), using the exact same recurrence and boundary resets as `score()`. Useful as `base_p` for `cmx_score_base`.
    Boundary positions (`stream < 0`) receive uniform 1/V; returns (probs, mean_nats)."""
    import jax
    import jax.numpy as jnp

    if len(stream) == 0:
        return np.zeros((0, V), dtype=np.float32), 0.0

    BOS = V

    @jax.jit
    def run_probs(P_, h0, X_):
        def f(h, xy):
            x, y = xy
            e = P_["emb"][x]
            h = jnp.where((x == BOS)[:, None], 0.0, h)
            eh = jnp.concatenate([e, h], -1)
            z, r = jax.nn.sigmoid(eh @ P_["Wz"] + P_["bz"]), jax.nn.sigmoid(eh @ P_["Wr"] + P_["br"])
            h = (1 - z) * h + z * jnp.tanh(jnp.concatenate([e, r * h], -1) @ P_["Wn"] + P_["bn"])
            logits = h @ P_["Wo"] + P_["bo"]
            lp = jax.nn.log_softmax(logits)
            pr = jax.nn.softmax(logits)
            m = y != BOS
            ll = jnp.take_along_axis(lp, jnp.minimum(y, V - 1)[:, None], 1)[:, 0] * m
            return h, (ll, pr)

        h, (ll, pr) = jax.lax.scan(f, h0, (X_[:, :-1].T, X_[:, 1:].T))
        return ll, pr, h

    Pj = {k: jnp.asarray(v) for k, v in P.items()}
    X = np.where(stream < 0, V, stream).astype(np.int32)
    if X[0] != V:
        X = np.concatenate([[V], X])
        shift = 1
    else:
        shift = 0
    n = len(X) - 1
    pad = (-n) % chunk
    Xp = np.concatenate([X, np.full(pad, V, dtype=np.int32)])
    out = np.zeros(len(Xp), dtype=np.float64)
    probs = np.full((len(Xp), V), 1.0 / V, dtype=np.float32)
    h = jnp.zeros((1, Pj["bz"].shape[0]))
    for i in range(0, n + pad, chunk):
        ll, pr, h = run_probs(Pj, h, jnp.asarray(Xp[None, i:i + chunk + 1]))
        out[i + 1:i + 1 + chunk] = -np.asarray(ll)[:, 0]
        probs[i + 1:i + 1 + chunk] = np.asarray(pr)[:, 0, :]
    out = out[shift:shift + len(stream)]
    probs = probs[shift:shift + len(stream)]
    real = stream >= 0
    probs[~real] = 1.0 / V
    mean = float(out[real].sum() / max(real.sum(), 1))
    return probs, mean
