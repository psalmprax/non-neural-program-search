"""Study 14, offline part: sequence models over programs (seqmodels.py), scored on held-out solved programs.

Corpus per pool: the programs the all-parts loop of study 13 solved (results10_loop_idiom_L7_{pool}_d600.json),
shuffled with a fixed seed and split 72% training, 8% validation (early stopping, smoothing weight), 20% test.
Settings were chosen on development pool 100 (see docs/project_log.md). Writes results14_offline.json with the
log-probability of every test program under every model."""
import paths  # results are read from and written to ../results
import json, os, sys, time

import numpy as np

import dsl
import seqmodels as SM

assert dsl.MAXLEN == 7, "run with TN_MAXLEN=7"
S = len(dsl.NAMES) + 1
MODELS = os.environ.get("SEQ_MODELS", "uni,kn2,kn3,kn4,hmm32,wfa16,gru32,kraus4c,kraus6r,kraus8c,kraus11r,kraus8c2,mps16").split(",")
pools = [int(x) for x in sys.argv[1].split(",")] if len(sys.argv) > 1 else [10, 11, 12, 13, 14]
fname = "results14_offline.json"
out = json.load(open(fname)) if os.path.exists(fname) else {}
for s in pools:
    d = json.load(open(f"results10_loop_idiom_L7_{s}_d600.json"))["arms"]["ALLd"]
    progs = [[dsl.TOK[x] for x in p] for p in d["progs"] if p]
    rng = np.random.default_rng(1000 + s)
    rng.shuffle(progs)
    n = len(progs)
    tr, va, te = progs[:int(.72 * n)], progs[int(.72 * n):int(.8 * n)], progs[int(.8 * n):]
    rec = out.get(str(s)) or {"n_train": len(tr), "n_val": len(va), "test_tokens": [min(len(q) + 1, dsl.MAXLEN) for q in te], "models": {}}
    for name in MODELS:
        t0 = time.time()
        m = SM.MPS(S, int(name[3:]), lr=0.1, noise=0.05) if name.startswith("mps") else SM.make(name, S)
        m.fit(tr, va)
        lp = [m.logprob(q, dsl.MAXLEN) for q in te]
        rec["models"][name] = {"logprob": lp, "n_params": int(m.n_params), "fit_s": time.time() - t0}
        if name.startswith("mps"):
            rec["models"][name].update(sweeps=m.sweeps_used, entropy=m.entropies(), bonds=[a.shape[2] for a in m.A[:-1]])
        bits = -sum(lp) / sum(rec["test_tokens"]) / np.log(2)
        print(f"pool {s} {name:9s} bits/token {bits:.3f} params {m.n_params:6d} {time.time()-t0:5.1f}s", flush=True)
    out[str(s)] = rec
    json.dump(out, open(fname, "w"))
