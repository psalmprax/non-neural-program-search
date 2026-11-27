"""Study 18: long-context prediction without hidden layers (see ctxmix.c).

Stream A, characters of program text: the .py files of this machine's CPython standard library (no download),
without tests, codec tables, bundled documentation and build data; files shuffled with seed 18; test = files
until 1 MB, validation = the next 0.5 MB, training = the next 6 MB. A stream boundary between files.
Stream B, payment tokens: BankSim (banksim.py), one stream per customer in time order, 60 tokens (category x
amount quartile); training = steps 0-119, validation = 120-139, test = 140-179.

  python3 run18.py prep                 build and cache both streams
  python3 run18.py kn A|B               Kneser-Ney orders 1..N on validation and test
  python3 run18.py dev A|B              context-mixer settings and ablations, validation only
  python3 run18.py gru A|B              the recurrent-net reference
  python3 run18.py kraus B              the purified-state model of study 17 under this protocol
  python3 run18.py test A|B             the fixed context mixer on the test part, and the tests L1-L3
"""
import glob, hashlib, json, os, random, sys, sysconfig, time
os.environ.setdefault("TN_MAXLEN", "7")
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "results")
CACHE = os.environ.get("NNPS_CACHE18", "/home/claude/data/cache18")      # streams and per-symbol scores (not in the repository)
os.makedirs(CACHE, exist_ok=True)
LN2 = np.log(2)


def prep_code():
    root = sysconfig.get_paths()["stdlib"]
    skip = ("site-packages", "dist-packages", "__pycache__", "/test/", "/tests/", "idle_test", "/encodings/", "/pydoc_data/", "/ensurepip/",
            "__phello__", "_sysconfigdata")
    files = sorted(p for p in glob.glob(os.path.join(root, "**", "*.py"), recursive=True) if not any(s in p for s in skip))
    random.Random(18).shuffle(files)
    parts, sizes, names = {"test": [], "val": [], "train": []}, {"test": 0, "val": 0, "train": 0}, {"test": [], "val": [], "train": []}
    limit = {"test": 1_000_000, "val": 500_000, "train": 6_000_000}
    order = ["test", "val", "train"]
    sha = hashlib.sha256()
    for p in files:
        b = open(p, "rb").read()
        if not b:
            continue
        while order and sizes[order[0]] >= limit[order[0]]:
            order.pop(0)
        if not order:
            break
        k = order[0]
        parts[k].append(np.concatenate([[-1], np.frombuffer(b, dtype=np.uint8).astype(np.int32)]))
        sizes[k] += len(b)
        names[k].append([os.path.relpath(p, root), len(b)])
        sha.update(b)
    out = {k: np.concatenate(v).astype(np.int32) for k, v in parts.items()}
    np.savez(os.path.join(CACHE, "A.npz"), **out)
    json.dump({"root": root, "files": names, "bytes": sizes, "sha256": sha.hexdigest()}, open(os.path.join(RES, "results18_corpus_A.json"), "w"))
    print(f"A: files train/val/test {len(names['train'])}/{len(names['val'])}/{len(names['test'])}, bytes {sizes}, sha256 {sha.hexdigest()[:16]}")


def prep_tokens():
    import banksim as B
    d = B.load()                                               # sorted by customer, then time
    tok, V = B.tokens(d)
    cust, per = d.customer.values, d.period.values
    start = np.flatnonzero(np.r_[True, cust[1:] != cust[:-1]])
    n = len(d) + len(start)
    S, P, C, R = np.full(n, -1, dtype=np.int32), np.full(n, -1, dtype=np.int8), np.full(n, -1, dtype=np.int32), np.full(n, -1, dtype=np.int64)
    F, Y = np.full(n, -1, dtype=np.int8), np.zeros(n, dtype=bool)
    pos = np.arange(len(d)) + np.searchsorted(start, np.arange(len(d)), side="right")     # one boundary before each customer
    S[pos], P[pos], R[pos], F[pos], Y[pos] = tok, per, np.arange(len(d)), d.fold.values, d.fraud.values.astype(bool)
    C[pos] = np.searchsorted(start, np.arange(len(d)), side="right") - 1
    np.savez(os.path.join(CACHE, "B.npz"), S=S, period=P, customer=C, row=R, V=V, fold=F, fraud=Y)
    print(f"B: {len(d)} tokens of {V} kinds, {len(start)} customers; train/val/test tokens {(P==0).sum()}/{(P==1).sum()}/{(P==2).sum()}")


def load(which):
    z = np.load(os.path.join(CACHE, f"{which}.npz"))
    if which == "A":
        return {k: z[k] for k in ("train", "val", "test")}
    return {k: z[k] for k in z.files}


def units_A(x):
    """File index of every position (for the bootstrap over files)."""
    return np.cumsum(x < 0) - 1


def boot(diff_nats, units, n=2000, seed=0):
    """Mean difference in bits per symbol with a 95% interval, resampling whole units (files or customers)."""
    u, inv = np.unique(units, return_inverse=True)
    s, c = np.bincount(inv, weights=diff_nats), np.bincount(inv).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(u), (n, len(u)))
    b = s[idx].sum(1) / c[idx].sum(1) / LN2
    return float(s.sum() / c.sum() / LN2), float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))


KN_D = (0.5, 0.75, 0.9, 0.95, 0.98)                            # discounts tried for the Kneser-Ney baseline


def kn_pick(which, ev_is_val):
    """The Kneser-Ney model (discount, order) with the lowest validation loss; nats at the evaluated positions."""
    best = None
    for d in KN_D:
        arr = np.load(os.path.join(CACHE, f"{which}_kn_d{d}.npy"))
        v = -arr[:, ev_is_val].mean(1) / LN2
        o = int(np.argmin(v))
        if best is None or v[o] < best["val_bits"]:
            best = {"val_bits": float(v[o]), "discount": d, "order": o + 1, "nats": -arr[o]}
    return best


def bins_table(nats, key, edges, labels, real):
    """Mean bits per symbol for each model within bins of `key` (position in the file, payments seen so far)."""
    b = np.digitize(key, edges)
    return {"labels": labels, "n": [int((real & (b == i)).sum()) for i in range(len(labels))],
            **{k: [float(v[real & (b == i)].mean() / LN2) if (real & (b == i)).any() else None for i in range(len(labels))] for k, v in nats.items()}}


def verdict(lo, hi, mean):
    return "PASS" if lo > 0 else ("FAIL" if mean < 0 else "INCONCLUSIVE")


def compressors(train, part):
    """Bits per character that general-purpose compressors need for `part` when they have already seen `train`
    (size of train+part minus size of train). Context only: they adapt while they compress."""
    import bz2, lzma, zlib
    tb = lambda x: np.where(x < 0, 0, x).astype(np.uint8).tobytes()      # boundary -> a zero byte
    a, b = tb(train), tb(part)
    n = int((part >= 0).sum())
    out = {}
    filt = [{"id": lzma.FILTER_LZMA2, "preset": 9 | lzma.PRESET_EXTREME, "dict_size": 1 << 26}]
    out["xz -9e"] = (len(lzma.compress(a + b, format=lzma.FORMAT_RAW, filters=filt)) - len(lzma.compress(a, format=lzma.FORMAT_RAW, filters=filt))) * 8 / n
    out["bzip2 -9 (no memory of the training text)"] = len(bz2.compress(b, 9)) * 8 / n
    out["gzip -9 (no memory of the training text)"] = len(zlib.compress(b, 9)) * 8 / n
    return out


def cm_top1(m, sym, aux=None, feat=None):
    """Score a stream with everything frozen and also report whether the most probable next symbol was the right one."""
    hit, nats = np.zeros(len(sym), dtype=bool), np.zeros(len(sym))
    one = np.zeros(1, dtype=np.int32)
    for i, s in enumerate(sym):
        a, f = (None if aux is None else aux[i:i + 1]), (None if feat is None else feat[i:i + 1])
        if s >= 0:
            hit[i] = int(np.argmax(m.next_dist(None if a is None else a[0], None if f is None else f[0]))) == s
        one[0] = s
        nats[i] = m.score(one, aux=a, feat=f)[0]
    return nats, hit


# ----------------------------------------------------------------------------------------- settings (fixed on validation)
CM_A = dict(nbits=8, orders=8, text=True, local_orders=(2, 3, 4, 5), local_text=(0, 1), match=(5, 12), limit_g=255, limit_l=255, lr=0.01, apm=True,
            delayed=True)                                      # the first default; the final setting CM_A is set below
CM_B = dict(nbits=6, orders=5, local_orders=(0, 1, 2), match=(2, 4), limit_g=255, limit_l=255, lr=0.01, apm=True, delayed=False)
GRU_B = (64,)
CM_B0 = dict(CM_B)
CM_B1 = {**CM_B0, "opt": "adagrad", "lr": 0.05}                # sweep s1 (results18_dev_B_s1.json); delayed training made no difference
# final: sweep s2 (results18_dev_B_s2.json) moved nothing by more than 0.001 bits except the local counts (0.011);
# the one change kept is the larger count limit
CM_B = {**CM_B1, "limit_g": 1023}
# added after the breakdown against the recurrent net (explore18_decomp.py, sweeps x1-x5), on validation only and before
# any test-period number of this stream was looked at: views of the past that whole-token contexts cannot express
CM_BX = {**CM_B, "node_mixer": True, "aux": ("cat1", "cat2", "cat3", "cat4", "set8", "set32", "ever", "last", "rate16"), "feat": ("pos", "logpos")}
DEV_BASE_B = {"s1": CM_B0, "s2": CM_B1, "s3": CM_B, "x1": CM_B, "x2": CM_B, "x3": CM_B, "x4": CM_B, "x5": CM_B}


CM_A0 = dict(CM_A)                                             # the first default (sweep s1, see logs/run18_dev_A_s1.log)
CM_A1 = {**CM_A0, "opt": "adagrad", "lr": 0.02}                # after the sweep of the mixer step (results18_dev_A_lr.json)
# final: every single change that lowered the validation loss in sweep s2 (results18_dev_A_s2.json), except orders=12 (3 GB)
CM_A = {**CM_A1, "orders": 10, "local_orders": (1, 2, 3, 4, 5, 6), "local_text": (0, 1, 7), "match": (4, 10), "limit_l": 30}
DEV_BASE = {"lr": CM_A0, "s2": CM_A1, "s3": CM_A}


def cm_A(cfg, data, parts=("val",), keep=None, learn=False):
    """Fit on the training files, then score the given parts with everything learned frozen (learn=True: keep learning)."""
    import ctxmix as CX
    cfg = dict(cfg)
    delayed = cfg.pop("delayed", False)
    m = CX.ContextMixer(**cfg)
    if keep is not None:
        m.set_inputs(keep(m.names))
    t0 = time.time()
    m.train_nats = m.fit(data["train"], delayed=delayed)
    fit_s = time.time() - t0
    out = {p: m.score(data[p], learn=learn) for p in parts}
    return out, fit_s, m.memory_mb(), m


def cm_B_cross(cfg, D):
    """The protocol of study 17: learn from the training-period payments of one half of the customers, then score every
    payment of the other half with everything frozen. Returns nats per position."""
    import ctxmix as CX
    S, per, fold = D["S"], D["period"], D["fold"]
    cfg = dict(cfg)
    cfg.pop("delayed", None)
    aux, feat = _aux_B(cfg, D), _feat_B(cfg, D)
    cut = lambda x, s: None if x is None else x[s]
    out = np.zeros(len(S))
    for f in (0, 1):
        m = CX.ContextMixer(**cfg)
        a = ((per == 0) & (fold == f)) | (S < 0)
        m.fit(S[a], aux=cut(aux, a), feat=cut(feat, a), delayed=True)       # scored customers are new to the tables: train for that
        sel = (fold == 1 - f) | (S < 0)
        out[sel] = m.score(S[sel], aux=cut(aux, sel), feat=cut(feat, sel))
        m.close()
    return out


def _aux_B(cfg, D):
    """Side contexts of tokctx.py if the setting names any ("aux": names); the most frequent category comes from the
    training period."""
    names = cfg.pop("aux", ())
    if not names:
        return None
    import tokctx
    S, per = D["S"], D["period"]
    major = int(np.bincount(S[per == 0] >> 2).argmax())
    cfg["n_aux"] = len(names)
    first = np.maximum.accumulate(np.where(S < 0, np.arange(len(S)), -1))
    cap = int(np.percentile((np.arange(len(S)) - first - 1)[per == 0], 95))      # where the training streams end (95% of training positions are below)
    return tokctx.side_contexts(S, 2, major, list(names), cap=cap)


def _feat_B(cfg, D):
    """Numeric inputs for the mixer if the setting names any ("feat"): the position in the customer's stream."""
    names = cfg.pop("feat", ())
    if not names:
        return None
    S = D["S"]
    seen = np.arange(len(S)) - np.maximum.accumulate(np.where(S < 0, np.arange(len(S)), -1)) - 1
    f = {"pos": seen / 100.0, "logpos": np.log1p(np.maximum(seen, 0)) / 5.0}
    cfg["n_feat"] = len(names)
    return np.stack([f[k] for k in names], 1)


def cm_B(cfg, D, keep=None, upto=2, top1=False):
    """Pass 1 learns from every customer's training-period payments; pass 2 replays each customer's stream up to the
    given period with everything frozen (local counts and matches rebuild the customer's own history) and scores it."""
    import ctxmix as CX
    S, per = D["S"], D["period"]
    cfg = dict(cfg)
    delayed = cfg.pop("delayed", False)
    aux, feat = _aux_B(cfg, D), _feat_B(cfg, D)
    cut = lambda x, s: None if x is None else x[s]
    m = CX.ContextMixer(**cfg)
    if keep is not None:
        m.set_inputs(keep(m.names))
    t0 = time.time()
    tr = (per == 0) | (S < 0)
    m.fit(S[tr], aux=cut(aux, tr), feat=cut(feat, tr), delayed=delayed)
    out = np.zeros(len(S))
    sel = per <= upto
    if top1:
        out[sel], hit = cm_top1(m, S[sel], cut(aux, sel), cut(feat, sel))
        full = np.zeros(len(S), dtype=bool)
        full[sel] = hit
        return out, full, m
    out[sel] = m.score(S[sel], aux=cut(aux, sel), feat=cut(feat, sel))
    return out, time.time() - t0, m


if __name__ == "__main__":
    what, which = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "")
    if what == "prep":
        prep_code()
        prep_tokens()
    elif what == "kn" and which == "A":
        import ngram_np as NG
        D = load("A")
        S = np.concatenate([D["train"], D["val"], D["test"]])
        a, b = len(D["train"]), len(D["train"]) + len(D["val"])
        idx = np.arange(len(S))
        t0 = time.time()
        res = {}
        for d in KN_D:                                        # orders up to 16: the validation loss was still falling at 10
            ev, out = NG.kneser_ney(S, idx < a, idx >= a, 256, 16, d=d)
            isv = ev < b
            res[d] = {n: (float(-out[n][isv].mean() / LN2), float(-out[n][~isv].mean() / LN2)) for n in out}
            np.save(os.path.join(CACHE, f"A_kn_d{d}.npy"), np.stack([out[n] for n in sorted(out)]))
            print(f"# discount {d}: " + "  ".join(f"{n}:{res[d][n][0]:.3f}" for n in sorted(out)) + f"   ({time.time()-t0:.0f}s)", flush=True)
        np.save(os.path.join(CACHE, "A_kn_ev.npy"), ev)
        json.dump({str(d): {str(n): v for n, v in r.items()} for d, r in res.items()}, open(os.path.join(RES, "results18_kn_A.json"), "w"), indent=1)
    elif what == "kn" and which == "B":
        import ngram_np as NG
        D = load("B")
        S, per = D["S"], D["period"]
        res = {}
        for d in KN_D:
            ev, out = NG.kneser_ney(S, per == 0, per >= 1, int(D["V"]), 8, d=d)
            isv = per[ev] == 1
            res[d] = {n: (float(-out[n][isv].mean() / LN2), float(-out[n][~isv].mean() / LN2)) for n in out}
            np.save(os.path.join(CACHE, f"B_kn_d{d}.npy"), np.stack([out[n] for n in sorted(out)]))
            print(f"# discount {d}: validation bits/token by order " + "  ".join(f"{n}:{res[d][n][0]:.3f}" for n in sorted(out)), flush=True)
        np.save(os.path.join(CACHE, "B_kn_ev.npy"), ev)
        json.dump({str(d): {str(n): v for n, v in r.items()} for d, r in res.items()}, open(os.path.join(RES, "results18_kn_B.json"), "w"), indent=1)
    elif what == "gru":
        import gru_char as G
        say = lambda m: print(m, flush=True)
        budget = float(os.environ.get("GRU_BUDGET", "2400" if which == "A" else "1200"))      # seconds of training on ONE core
        if which == "A":
            D = load("A")
            sub = D["val"][:150_000]                              # checkpoints are compared on the first 150,000 validation characters
            H = int(os.environ.get("GRU_H", "256"))               # 256 is the pre-registered reference; larger ones are exploratory
            tag = "" if H == 256 else str(H)
            P, info = G.train(D["train"], sub, 256, H=H, E=64, T=128, B=64, lr=2e-3, budget_s=budget, seed=0, log=say)
            np.savez(os.path.join(CACHE, f"A_gru{tag}_params.npz"), **P)
            out, mean = G.score(P, D["val"], 256)
            info["val_bits"] = mean / LN2
            say(f"gru{tag} A: validation {info['val_bits']:.4f} bits/char")
            json.dump(info, open(os.path.join(RES, f"results18_gru{tag}_A.json"), "w"), indent=1)
        else:
            D = load("B")
            S, per, V = D["S"], D["period"], int(D["V"])
            H = int(os.environ.get("GRU_H", "64"))
            tr = S[(per == 0) | (S < 0)]                          # training-period payments of every customer
            tv, pv = S[(per <= 1)], per[per <= 1]                 # for validation: the same streams continued through steps 120-139

            def val_fn(P, run):
                out, _ = G.score(P, tv, V, run=run)
                return out[pv == 1].mean()
            seed = int(os.environ.get("GRU_SEED", "0"))            # seed 0 is the registered run; others are repeats
            tag = f"{H}" if seed == 0 else f"{H}_s{seed}"
            P, info = G.train(tr, None, V, H=H, E=16, T=192, B=64, lr=3e-3, budget_s=budget, seed=seed, log=say, val_fn=val_fn, n_val=30)
            np.savez(os.path.join(CACHE, f"B_gru{tag}_params.npz"), **P)
            out, _ = G.score(P, S, V)                             # every customer's whole stream, the state carried from the first payment
            np.save(os.path.join(CACHE, f"B_gru{tag}.npy"), out)
            info["val_bits"] = float(out[per == 1].mean() / LN2)
            say(f"gru{tag} B: validation {info['val_bits']:.4f} bits/token (test scored and stored, not shown here)")
            json.dump(info, open(os.path.join(RES, f"results18_gru{tag}_B.json"), "w"), indent=1)
    elif what == "dev" and which == "A":
        D = load("A")
        real, tr = D["val"] >= 0, D["train"] >= 0
        stage = sys.argv[3]
        path = os.path.join(RES, f"results18_dev_A_{stage}.json")
        only = lambda k: (lambda names: {n for n in names if n.startswith("order ") and int(n.split()[1]) <= k} | {"bias"})
        base = dict(DEV_BASE[stage])
        rec = {"base": {k: (list(v) if isinstance(v, tuple) else v) for k, v in base.items()}, "rows": []}

        def run(name, cfg, keep=None, save=None):
            out, fit_s, mem, m = cm_A(cfg, D, keep=keep)
            b_ = float(out["val"][real].mean() / LN2)
            rec["rows"].append({"name": name, "val_bits": b_, "fit_s": fit_s, "tables_mb": mem,
                                "train_bits_while_learning": float(m.train_nats[tr].mean() / LN2)})
            print(f"{name:66s} validation {b_:.4f} bits/char   fit {fit_s:4.0f}s  tables {mem:5.0f} MB", flush=True)
            if save:
                np.save(os.path.join(CACHE, f"A_cm_{save}_val.npy"), out["val"])
                np.save(os.path.join(CACHE, f"A_cm_{save}_train.npy"), m.train_nats.astype(np.float32))
            m.close()
            json.dump(rec, open(path, "w"), indent=1)
        if stage == "lr":                                       # the step of the mixer (the first sweep showed it matters most)
            for opt, lrs in (("sgd", (0.001, 0.0003)), ("adagrad", (0.02, 0.05, 0.15))):
                for lr in lrs:
                    run(f"mixer step: {opt} {lr}", {**base, "opt": opt, "lr": lr})
        elif stage == "s2":                                     # one change at a time around the base
            run("base", base)
            for k, vals in (("limit_g", (1023,)), ("limit_l", (30, 1023)), ("apm", (False,)), ("match", ((4, 10), (6, 16), (8, 24), (5, 0))),
                            ("orders", (6, 10, 12)), ("local_orders", ((1, 2, 3), (2, 3, 4, 5, 6), (1, 2, 3, 4, 5, 6))),
                            ("local_text", ((), (0, 1, 7))), ("hbits_local", (16,)), ("hbits_max", (20,))):
                for v in vals:
                    run(f"base but {k}={v}", {**base, k: v})
        elif stage == "s3":                                     # the final setting and what each part adds (inputs masked)
            run("final", base, save="final")
            run("final but trained without delayed tables", {**base, "delayed": False})
            for k in (1, 2, 3, 4, 5, 6, 8):
                run(f"only the last {k} characters", base, keep=only(k), save="last3" if k == 3 else None)
            run("last 8 characters + word and line contexts", base, keep=lambda names: {n for n in names if not n.startswith("local") and not n.startswith("match")})
            run("all but the match models", base, keep=lambda names: {n for n in names if not n.startswith("match")})
            run("all but the local counts", base, keep=lambda names: {n for n in names if not n.startswith("local")})
            run("all but the word and line contexts", base, keep=lambda names: {n for n in names if n.startswith("order ") or n.startswith("local order") or n.startswith("match") or n == "bias"})
    elif what == "dev" and which == "B":
        D = load("B")
        va = D["period"] == 1
        stage = sys.argv[3]
        path = os.path.join(RES, f"results18_dev_B_{stage}.json")
        base = dict(DEV_BASE_B[stage])
        rec = {"base": {k: (list(v) if isinstance(v, tuple) else v) for k, v in base.items()}, "rows": []}
        only = lambda k: (lambda names: {n for n in names if n.startswith("order ") and int(n.split()[1]) <= k} | {"bias"})

        def run(name, cfg, keep=None):
            out, secs, m = cm_B(cfg, D, keep=keep, upto=1)       # the test period is not even scored here
            b_ = float(out[va].mean() / LN2)
            rec["rows"].append({"name": name, "val_bits": b_, "seconds": secs})
            print(f"{name:58s} validation {b_:.4f} bits/token   {secs:4.1f}s", flush=True)
            m.close()
            json.dump(rec, open(path, "w"), indent=1)
        if stage == "s1":                                       # mixer step and the way of training
            for delayed in (False, True):
                for opt, lrs in (("sgd", (0.01, 0.003, 0.001)), ("adagrad", (0.02, 0.05, 0.15))):
                    for lr in lrs:
                        run(f"{opt} {lr}, delayed={delayed}", {**base, "opt": opt, "lr": lr, "delayed": delayed})
        elif stage == "s2":                                     # one change at a time around the base
            run("base", base)
            for k, vals in (("limit_g", (60, 1023)), ("limit_l", (30, 1023)), ("apm", (False,)), ("match", ((0, 0), (3, 6), (4, 8), (2, 0))),
                            ("orders", (3, 7)), ("local_orders", ((), (0,), (0, 1), (0, 1, 2, 3), (0, 1, 2, 3, 4)))):
                for v in vals:
                    run(f"base but {k}={v}", {**base, k: v})
        elif stage == "x1":                                     # after the breakdown against the recurrent net: recency and factored views
            run("registered setting", base)
            for lim in (2, 4, 8, 16):
                run(f"all local counts stop at {lim}", {**base, "limit_l": lim})
            for lim in (2, 4, 8):
                run(f"+ recent counts (order 0), stop at {lim}", {**base, "fast_orders": (0,), "limit_fast": lim})
            run("+ recent counts (orders 0, 1), stop at 4", {**base, "fast_orders": (0, 1), "limit_fast": 4})
            import tokctx
            for nm in tokctx.NAMES:
                run(f"+ side context {nm}", {**base, "aux": (nm,)})
            for nm in tokctx.NAMES:
                run(f"+ side context {nm}, also counted inside the stream", {**base, "aux": (nm,), "local_aux": (0,)})
            run("+ all side contexts", {**base, "aux": tuple(tokctx.NAMES)})
            run("+ all side contexts, all also inside the stream", {**base, "aux": tuple(tokctx.NAMES), "local_aux": tuple(range(len(tokctx.NAMES)))})
        elif stage == "x3":                                     # the stream drifts with the calendar: position in the stream as a context
            import tokctx
            nine, hab = tuple(tokctx.NAMES), tuple(tokctx.habit_names(15, 12))
            run("registered setting", base)
            for w in (5, 10, 20, 30):
                run(f"+ position in steps of {w}", {**base, "aux": (f"pos{w}",)})
            run("+ position in steps of 10 and 30", {**base, "aux": ("pos10", "pos30")})
            run("+ the 9 side contexts + position (10)", {**base, "aux": nine + ("pos10",)})
            run("+ the 9 side contexts + position (10, 30)", {**base, "aux": nine + ("pos10", "pos30")})
            run("+ the 9 side contexts + habits + position (10, 30)", {**base, "aux": nine + hab + ("pos10", "pos30")})
            run("+ the 9 side contexts + position (10, 30), orders 0-3", {**base, "aux": nine + ("pos10", "pos30"), "orders": 3})
            for lg in (30, 60):
                run(f"+ the 9 side contexts + position (10, 30), global counts stop at {lg}", {**base, "aux": nine + ("pos10", "pos30"), "limit_g": lg})
        elif stage == "x4":                                     # mixer weights per tree node; position as a numeric input
            import tokctx
            nine, hab = tuple(tokctx.NAMES), tuple(tokctx.habit_names(15, 12))
            run("registered setting", base)
            run("+ node weights", {**base, "node_mixer": True})
            run("+ node weights + position context (10)", {**base, "node_mixer": True, "aux": ("pos10",)})
            run("+ position as a number", {**base, "feat": ("pos",)})
            run("+ node weights + position as a number", {**base, "node_mixer": True, "feat": ("pos",)})
            run("+ node weights + position and log position as numbers", {**base, "node_mixer": True, "feat": ("pos", "logpos")})
            run("+ node weights + log position as a number", {**base, "node_mixer": True, "feat": ("logpos",)})
            run("+ 9 side contexts + node weights", {**base, "node_mixer": True, "aux": nine})
            run("+ 9 side contexts + node weights + position numbers", {**base, "node_mixer": True, "aux": nine, "feat": ("pos", "logpos")})
            run("+ 9 side contexts + habits + node weights + position numbers", {**base, "node_mixer": True, "aux": nine + hab, "feat": ("pos", "logpos")})
            for opt, lr in (("adagrad", 0.02), ("adagrad", 0.15)):
                run(f"+ 9 side contexts + node weights + position numbers, mixer step {lr}", {**base, "node_mixer": True, "aux": nine, "feat": ("pos", "logpos"), "lr": lr})
        elif stage == "x5":                                     # joint contexts
            import tokctx
            nine = tuple(tokctx.NAMES)
            b2 = {**base, "node_mixer": True, "feat": ("pos", "logpos")}
            run("9 side contexts + node weights + position numbers", {**b2, "aux": nine})
            for extra in (("ntrate",), ("ntrate*cat1",), ("ntrate*last",), ("last*cat2",), ("last*pos30",), ("set8*cat1",), ("set32*cat1",), ("last*set32",), ("ever*cat1",), ("ever*last",)):
                run(f"  + {extra[0]}", {**b2, "aux": nine + extra})
            run("  + all of these", {**b2, "aux": nine + ("ntrate", "ntrate*cat1", "ntrate*last", "last*cat2", "last*pos30", "set8*cat1", "set32*cat1", "last*set32", "ever*cat1", "ever*last")})
        elif stage == "x2":                                     # habit and recency of every category, one side context each
            import tokctx
            hab = tuple(tokctx.habit_names(15, 12))
            run("registered setting", base)
            run("+ habit contexts", {**base, "aux": hab})
            run("+ the 9 side contexts of x1", {**base, "aux": tuple(tokctx.NAMES)})
            run("+ the 9 side contexts + habit contexts", {**base, "aux": tuple(tokctx.NAMES) + hab})
            run("+ last, set32, cat4 + habit contexts", {**base, "aux": ("last", "set32", "cat4") + hab})
            run("+ the 9 side contexts + habit contexts, orders 0-3 only", {**base, "aux": tuple(tokctx.NAMES) + hab, "orders": 3})
            for opt, lr in (("adagrad", 0.02), ("adagrad", 0.15), ("sgd", 0.001)):
                run(f"+ the 9 side contexts + habit contexts, mixer step {opt} {lr}", {**base, "aux": tuple(tokctx.NAMES) + hab, "opt": opt, "lr": lr})
        elif stage == "s3":                                     # the final setting and what each part adds
            run("final", base)
            for k in (0, 1, 2, 3, 5):
                run(f"only the last {k} tokens", base, keep=only(k))
            run("all but the match models", base, keep=lambda names: {n for n in names if not n.startswith("match")})
            run("all but the local counts", base, keep=lambda names: {n for n in names if not n.startswith("local")})
    elif what == "test" and which == "A":
        import gru_char as G
        D = load("A")
        na, nv, test = len(D["train"]), len(D["val"]), D["test"]
        real, units = test >= 0, units_A(test)
        ev = np.load(os.path.join(CACHE, "A_kn_ev.npy"))
        isv = ev < na + nv
        kn = kn_pick("A", isv)
        nats, hits, info = {}, {}, {"kneser_ney": {k: kn[k] for k in ("val_bits", "discount", "order")}}
        nats["kn"] = np.zeros(len(test))
        nats["kn"][ev[~isv] - na - nv] = kn["nats"][~isv]
        for tag in ("", "512"):                                 # 256 units: pre-registered; 512 units and a longer run: exploratory
            if os.path.exists(os.path.join(CACHE, f"A_gru{tag}_params.npz")):
                P = dict(np.load(os.path.join(CACHE, f"A_gru{tag}_params.npz")))
                (nats["gru" + tag], hits["gru" + tag]), _ = G.score(P, test, 256, top1=True)
                info["gru" + tag] = json.load(open(os.path.join(RES, f"results18_gru{tag}_A.json")))
        only3 = lambda names: {n for n in names if n.startswith("order ") and int(n.split()[1]) <= 3} | {"bias"}
        for name, keep in (("cm", None), ("cm_last3", only3)):
            t0 = time.time()
            out, fit_s, mem, m = cm_A(CM_A, D, keep=keep)       # validation is scored first, then the test part
            nats[name], hits[name] = cm_top1(m, test)
            info[name] = {"val_bits": float(out["val"][D["val"] >= 0].mean() / LN2), "fit_s": fit_s, "tables_mb": mem, "seconds": time.time() - t0}
            m.close()
            print(f"# {name}: validation {info[name]['val_bits']:.4f}, fitted in {fit_s:.0f}s, all in {time.time()-t0:.0f}s", flush=True)
        import ctxmix as CX                                    # adaptive: every test file is predicted, then learned (training simply continues)
        cfg = dict(CM_A); cfg.pop("delayed")
        m = CX.ContextMixer(**cfg)
        m.fit(D["train"], delayed=True)
        nats["cm_adaptive"] = m.fit(test, delayed=True)
        m.close()
        comp = compressors(D["train"], test)
        res = {"n_chars": int(real.sum()), "n_files": int(units.max() + 1), "info": info, "compressors_bits": comp,
               "bits": {k: float(v[real].mean() / LN2) for k, v in nats.items()},
               "top1": {k: float(v[real].mean()) for k, v in hits.items()}}
        pos = np.arange(len(test)) - np.maximum.accumulate(np.where(test < 0, np.arange(len(test)), 0))
        res["by_position"] = bins_table(nats, pos, [1000, 4000, 16000], ["first 1,000 characters", "1,000-4,000", "4,000-16,000", "after 16,000"], real)
        res["top1_by_position"] = bins_table({k: -v.astype(float) * LN2 for k, v in hits.items()}, pos, [1000, 4000, 16000], ["a", "b", "c", "d"], real)
        res["top1_by_position"] = {k: ([-x for x in v] if k in hits else v) for k, v in res["top1_by_position"].items()}
        res["confident"] = {k: float((np.exp(-nats[k][real]) >= 0.9).mean()) for k in ("kn", "gru", "cm")}
        tests = {}
        for tag, other in (("L1 context mixer vs Kneser-Ney", "kn"), ("L2 context mixer vs recurrent net", "gru"), ("L3 context mixer vs the same limited to 3 characters", "cm_last3")):
            mean, lo, hi = boot((nats[other] - nats["cm"])[real], units[real])
            tests[tag] = {"gain_bits": mean, "lo": lo, "hi": hi, "verdict": verdict(lo, hi, mean)}
        res["tests"] = tests
        np.savez(os.path.join(CACHE, "A_test_nats.npz"), **nats, **{"hit_" + k: v for k, v in hits.items()})
        json.dump(res, open(os.path.join(RES, "results18_test_A.json"), "w"), indent=1)
        for k, v in res["bits"].items():
            print(f"{k:14s} {v:.4f} bits/char" + (f"   next character right {100*res['top1'][k]:.1f}%" if k in res["top1"] else ""))
        for k, v in comp.items():
            print(f"{k:45s} {v:.3f} bits/char")
        for k, v in tests.items():
            print(f"{k}: {v['gain_bits']:+.4f} bits ({v['lo']:+.4f} to {v['hi']:+.4f}) -> {v['verdict']}")
    elif what == "test" and which == "B":
        import ctxmix as CX
        D = load("B")
        S, per, cust, V = D["S"], D["period"], D["customer"], int(D["V"])
        te, real = per == 2, S >= 0
        ev = np.load(os.path.join(CACHE, "B_kn_ev.npy"))
        kn = kn_pick("B", per[ev] == 1)
        nats, hits, info = {}, {}, {"kneser_ney": {k: kn[k] for k in ("val_bits", "discount", "order")}}
        nats["kn"] = np.zeros(len(S))
        nats["kn"][ev] = kn["nats"]
        for H in GRU_B:
            nats[f"gru{H}"] = np.load(os.path.join(CACHE, f"B_gru{H}.npy"))
            info[f"gru{H}"] = json.load(open(os.path.join(RES, f"results18_gru{H}_B.json")))
        if os.path.exists(os.path.join(CACHE, "B_gru64_s1.npy")):      # a repeat of the recurrent net with another seed (not the registered run)
            nats["gru64_repeat"] = np.load(os.path.join(CACHE, "B_gru64_s1.npy"))
            info["gru64_repeat"] = json.load(open(os.path.join(RES, "results18_gru64_s1_B.json")))
        only3 = lambda names: {n for n in names if n.startswith("order ") and int(n.split()[1]) <= 3} | {"bias"}
        for name, cfg, keep in (("cm", CM_B, None), ("cm_last3", CM_B, only3), ("cm_plus", CM_BX, None)):
            nats[name], hits[name], m = cm_B(cfg, D, keep=keep, top1=True)      # every customer's whole stream, everything frozen
            info[name] = {"val_bits": float(nats[name][per == 1].mean() / LN2), "tables_mb": m.memory_mb()}
            m.close()
        ref = max(GRU_B, key=lambda H: -info[f"gru{H}"]["val_bits"])      # the recurrent net with the lower validation loss
        res = {"n_tokens": int(te.sum()), "n_customers": int(len(np.unique(cust[te]))), "info": info, "recurrent_reference": f"gru{ref}",
               "bits": {k: float(v[te].mean() / LN2) for k, v in nats.items()}, "top1": {k: float(v[te].mean()) for k, v in hits.items()}}
        first = np.maximum.accumulate(np.where(S < 0, np.arange(len(S)), 0))
        seen = np.arange(len(S)) - first - 1                   # payments of this customer before the one predicted
        res["by_history"] = bins_table(nats, seen, [16, 64, 128], ["fewer than 16 earlier payments", "16-63", "64-127", "128 or more"], te)
        tests = {}
        for tag, other, mine in (("L1 context mixer vs Kneser-Ney", "kn", "cm"), ("L2 context mixer vs recurrent net", f"gru{ref}", "cm"),
                                 ("L3 context mixer vs the same limited to 3 tokens", "cm_last3", "cm"),
                                 ("L4a (added) mixer with side contexts vs recurrent net", f"gru{ref}", "cm_plus"),
                                 ("L4b (added) mixer with side contexts vs registered mixer", "cm", "cm_plus")):
            mean, lo, hi = boot((nats[other] - nats[mine])[te], cust[te])
            tests[tag] = {"gain_bits": mean, "lo": lo, "hi": hi, "verdict": verdict(lo, hi, mean)}
        res["tests"] = tests
        np.savez(os.path.join(CACHE, "B_test_nats.npz"), **nats, **{"hit_" + k: v for k, v in hits.items()})
        json.dump(res, open(os.path.join(RES, "results18_test_B.json"), "w"), indent=1)
        for k, v in res["bits"].items():
            print(f"{k:14s} {v:.4f} bits/token" + (f"   next token right {100*res['top1'][k]:.1f}%" if k in res["top1"] else ""))
        for k, v in tests.items():
            print(f"{k}: {v['gain_bits']:+.4f} bits ({v['lo']:+.4f} to {v['hi']:+.4f}) -> {v['verdict']}")
    elif what == "fraud":
        # the protocol of study 17: models learn from one half of the customers and score the other half
        from sklearn.metrics import average_precision_score, roc_auc_score
        D = load("B")
        row, ok = D["row"], D["row"] >= 0
        n = int(ok.sum())
        per, cust, y = np.zeros(n, dtype=int), np.zeros(n, dtype=int), np.zeros(n, dtype=bool)
        per[row[ok]], cust[row[ok]], y[row[ok]] = D["period"][ok], D["customer"][ok], D["fraud"][ok]
        mine = {}
        for name, cfg in (("cm", CM_B), ("cm_plus", CM_BX)):
            out = cm_B_cross(cfg, D)
            mine[name] = np.zeros(n)
            mine[name][row[ok]] = out[ok]
        import banksim as _B
        c17 = os.path.join(os.path.dirname(_B.CSV), "cache17")    # the cache of study 17 (surprise of its sequence models)
        np.savez(os.path.join(c17, "surprise18.npz"), **mine)
        z = np.load(os.path.join(c17, "surprise.npz"))
        S = {**{k.replace("_AND_", "&"): z[k] for k in z.files}, **mine}
        te, va = per == 2, per == 1
        res = {"bits_test": {k: float(v[te].mean() / LN2) for k, v in S.items()},
               "ap_val": {k: float(average_precision_score(y[va], v[va])) for k, v in S.items()},
               "ap_test": {k: float(average_precision_score(y[te], v[te])) for k, v in S.items()},
               "auc_test": {k: float(roc_auc_score(y[te], v[te])) for k, v in S.items()}}
        ids, inv = np.unique(cust[te], return_inverse=True)
        rows_of = [np.flatnonzero(inv == i) for i in range(len(ids))]
        yt = y[te]

        def ap_diff(a, b, n=500):
            rng = np.random.default_rng(0)
            sa, sb, ds = S[a][te], S[b][te], []
            for _ in range(n):
                idx = np.concatenate([rows_of[i] for i in rng.integers(0, len(ids), len(ids))])
                ds.append(average_precision_score(yt[idx], sa[idx]) - average_precision_score(yt[idx], sb[idx]))
            return float(res["ap_test"][a] - res["ap_test"][b]), float(np.percentile(ds, 2.5)), float(np.percentile(ds, 97.5))
        tests = {}
        best = min(mine, key=lambda k: S[k][va].mean())           # the mixer setting with the lower validation bits per token (the registered rule)
        res["mixer_setting_by_validation_bits"] = best
        res["bits_val"] = {k: float(v[va].mean() / LN2) for k, v in S.items()}
        for other in ("kraus8c4", "hmm32", "kn3"):
            mean, lo, hi = boot((S[other] - S[best])[te], cust[te])
            tests[f"bits per token: {best} vs {other}"] = {"gain_bits": mean, "lo": lo, "hi": hi, "verdict": verdict(lo, hi, mean)}
        for name in mine:
            mean, lo, hi = ap_diff(name, "kraus8c4")
            tests[f"F1 fraud score (AP): {name} vs purified state"] = {"gain_ap": mean, "lo": lo, "hi": hi, "verdict": verdict(lo, hi, mean)}
        res["tests"] = tests
        json.dump(res, open(os.path.join(RES, "results18_fraud.json"), "w"), indent=1)
        for k in S:
            print(f"{k:14s} test {res['bits_test'][k]:.3f} bits/token   AP validation {res['ap_val'][k]:.3f} test {res['ap_test'][k]:.3f}   AUC {res['auc_test'][k]:.3f}")
        for k, v in tests.items():
            g_ = v.get("gain_bits", v.get("gain_ap"))
            print(f"{k}: {g_:+.4f} ({v['lo']:+.4f} to {v['hi']:+.4f}) -> {v['verdict']}")
