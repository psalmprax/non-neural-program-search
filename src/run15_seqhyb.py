"""Study 15, H6: sequence-model hybrids and the locally-purified-state check, on study 14's splits.
Adds to results14_offline.json: kraus12c4 (4 operators per symbol, D=12; best purified state on development
pool 100), kn4&kraus12c4:geo and kn4&gru32:geo (geometric mean of next-symbol distributions; the form chosen
on development pool 100)."""
import paths  # results are read from and written to ../results
import json, time

import numpy as np

import dsl
import seqmodels as SM

assert dsl.MAXLEN == 7, "run with TN_MAXLEN=7"
S = len(dsl.NAMES) + 1
out = json.load(open("results14_offline.json"))
for s in [10, 11, 12, 13, 14]:
    d = json.load(open(f"results10_loop_idiom_L7_{s}_d600.json"))["arms"]["ALLd"]
    progs = [[dsl.TOK[x] for x in p] for p in d["progs"] if p]
    rng = np.random.default_rng(1000 + s)
    rng.shuffle(progs)
    n = len(progs)
    tr, va, te = progs[:int(.72 * n)], progs[int(.72 * n):int(.8 * n)], progs[int(.8 * n):]
    rec = out[str(s)]
    assert rec["test_tokens"] == [min(len(q) + 1, dsl.MAXLEN) for q in te]       # same split as study 14
    M = {}
    for name in ("kn4", "gru32", "kraus12c4"):
        t0 = time.time()
        M[name] = SM.make(name, S).fit(tr, va)
        if name == "kraus12c4":
            rec["models"][name] = {"logprob": [M[name].logprob(q, dsl.MAXLEN) for q in te], "n_params": int(M[name].n_params), "fit_s": time.time() - t0}
        else:                                                   # deterministic refits reproduce study 14
            assert np.allclose([M[name].logprob(q, dsl.MAXLEN) for q in te], rec["models"][name]["logprob"])
    for a, b in (("kn4", "kraus12c4"), ("kn4", "gru32")):
        e = SM.Ensemble([M[a], M[b]], "geo")
        rec["models"][f"{a}&{b}:geo"] = {"logprob": [e.logprob(q, dsl.MAXLEN) for q in te], "n_params": int(e.n_params), "fit_s": 0.0}
    for k in ("kraus12c4", "kn4&kraus12c4:geo", "kn4&gru32:geo"):
        print(f"pool {s} {k:18s} {-sum(rec['models'][k]['logprob']) / sum(rec['test_tokens']) / np.log(2):.3f} bits/token", flush=True)
    json.dump(out, open("results14_offline.json", "w"))
