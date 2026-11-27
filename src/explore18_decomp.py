"""Study 18, exploratory (validation period of the payment stream only): split the loss of the recurrent net and of the
context mixer into three decisions (transport or not, which other category, amount quartile) and compare their
average predicted shares with the truth. Needs the repeat run of the recurrent net (GRU_SEED=1 python3 run18.py gru B)."""
import os, sys; os.environ["TN_MAXLEN"] = "7"
import numpy as np, run18 as R, tokctx, gru_char as G, ctxmix as CX
import jax, jax.numpy as jnp
LN2 = np.log(2)
D = R.load("B"); S, per, cust = D["S"], D["period"], D["customer"]; V = 60
sel = per <= 1; Ss = S[sel]; ps = per[sel]; va = ps == 1
# GRU: full distributions on validation tokens
P = {k: jnp.asarray(v) for k, v in np.load(os.path.join(R.CACHE, "B_gru64_s1_params.npz")).items()}
def step(h, x):
    e = P["emb"][x]; h = jnp.where(x == V, 0.0, h); eh = jnp.concatenate([e, h])
    zz, rr = jax.nn.sigmoid(eh @ P["Wz"] + P["bz"]), jax.nn.sigmoid(eh @ P["Wr"] + P["br"])
    h = (1 - zz) * h + zz * jnp.tanh(jnp.concatenate([e, rr * h]) @ P["Wn"] + P["bn"])
    return h, jax.nn.log_softmax(h @ P["Wo"] + P["bo"])
X = np.where(Ss < 0, V, Ss).astype(np.int32)
_, LP = jax.lax.scan(step, jnp.zeros(64), jnp.asarray(X[:-1]))
LPg = np.asarray(LP)                                           # LPg[i] = distribution of token i+1
Gd = np.exp(LPg[np.flatnonzero(va) - 1])                        # (n_val, 60)
# mixer+: full distributions on validation tokens
def mixer_dists(cfg):
    cfg = dict(cfg); cfg.pop("delayed"); aux = R._aux_B(cfg, D)
    m = CX.ContextMixer(**cfg); tr = (per == 0) | (S < 0)
    m.fit(S[tr], aux=None if aux is None else aux[tr])
    out = np.zeros((int(va.sum()), 64)); one = np.zeros(1, dtype=np.int32); j = 0
    ax = None if aux is None else aux[sel]
    for i, s in enumerate(Ss):
        if va[i]:
            out[j] = m.next_dist(None if ax is None else ax[i]); j += 1
        one[0] = s; m.score(one, aux=None if ax is None else ax[i:i + 1])
    m.close(); return out[:, :60] / out[:, :60].sum(1, keepdims=True)
y = Ss[va]; cat, q = y // 4, y % 4
def parts(Dm, name):
    Dc = Dm.reshape(-1, 15, 4).sum(2)                           # category marginal
    pt = Dc[:, 12]; nt = cat != 12
    l_all = -np.log2(Dm[np.arange(len(y)), y]).mean()
    l1 = -np.log2(np.where(nt, 1 - pt, pt)).mean()
    l2 = -(np.log2(Dc[np.arange(len(y)), cat] / (1 - pt)) * nt).sum() / len(y)
    l3 = -np.log2(Dm[np.arange(len(y)), y] / Dc[np.arange(len(y)), cat])
    print(f"{name:26s} total {l_all:.4f} = transport or not {l1:.4f} + which other category {l2:.4f} + amount quartile {l3.mean():.4f}  (quartile part: transport tokens {l3[~nt].sum()/len(y):.4f}, others {l3[nt].sum()/len(y):.4f})")
    return Dc
parts(Gd, "recurrent net (repeat run)")
import tokctx
for nm, cfg in (("mixer, registered", R.CM_B), ("mixer + 9 side contexts", {**R.CM_B, "aux": tuple(tokctx.NAMES)})):
    Dm = mixer_dists(cfg); parts(Dm, nm)
    np.save(f"{R.CACHE}/dist_{nm.split()[-2] if 'side' in nm else 'reg'}.npy", Dm)
np.save(os.path.join(R.CACHE, "dist_gru.npy"), Gd)
# average predicted quartile shares on transport tokens, against the truth
nt = cat != 12
print("validation transport tokens, true quartile shares:", np.round(np.bincount(q[~nt], minlength=4) / (~nt).sum(), 4))
print("recurrent net's mean predicted shares (given transport):", np.round((Gd.reshape(-1, 15, 4)[~nt, 12] / Gd.reshape(-1, 15, 4)[~nt, 12].sum(1, keepdims=True)).mean(0), 4))
print("mixer+'s mean predicted shares (given transport):       ", np.round((Dm.reshape(-1, 15, 4)[~nt, 12] / Dm.reshape(-1, 15, 4)[~nt, 12].sum(1, keepdims=True)).mean(0), 4))
print("true category shares on validation (food, health, wellness, transport):", np.round([np.mean(cat == c) for c in (3, 4, 14, 12)], 4))
print("recurrent net's mean predicted:", np.round(Gd.reshape(-1, 15, 4).sum(2).mean(0)[[3, 4, 14, 12]], 4), " mixer+:", np.round(Dm.reshape(-1, 15, 4).sum(2).mean(0)[[3, 4, 14, 12]], 4))
