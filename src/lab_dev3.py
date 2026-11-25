"""Dev runs of the 'booster' ideas on the unsaturated regime. Usage: python3 lab_dev3.py <regime> <exp,exp,...>"""
import paths  # results are read from and written to ../results
import json, os, pickle, sys, time
import numpy as np
from dsl import make_dataset, FEAT_CARD
import lab, autofeat
from lab import Proto, evaluate, profile, StepsToGo, relabel

regime, exps = sys.argv[1], sys.argv[2].split(",")
NTR, NTE, B = int(os.environ.get("NTR", 20000)), 300, int(os.environ.get("BUD", 1000))
from dsl import MAXLEN


def data(n, seed):
    f = f"cache_{regime}_{n}_{seed}.pkl" if MAXLEN == 5 else f"cache_L{MAXLEN}_{regime}_{n}_{seed}.pkl"
    if os.path.exists(f):
        return pickle.load(open(f, "rb"))
    d = make_dataset(n, regime, seed)
    pickle.dump(d, open(f, "wb"))
    return d


train, val, test = data(NTR, 100), data(1500, 101), data(NTE, 102)
ref_len = np.array([len(t["prog"]) for t in test])
PROTOS = {"hand": Proto("exec"), "grammar": Proto("exec:g", autofeat.featurize, autofeat.CARDS),
          "both": Proto("exec:b", autofeat.both, FEAT_CARD + autofeat.CARDS)}
MODELS = {"blind": lab.Blind, "nb": lab.NaiveBayes, "gbt": lab.Boosted, "ll2": lambda: lab.LogLinear(True), "mlp": lab.Neural,
          "ll": lambda: lab.LogLinear(False), "mem": lab.HammingMemory, "aode": lab.AODE}
import tt
MODELS.update({"tt32": lambda: tt.TT(32, max_sweeps=6, inner=6), "tt48": lambda: tt.TT(48, max_sweeps=6, inner=6),
               "tt26": lambda: tt.TT(26, max_sweeps=6, inner=6), "tt32born": lambda: tt.TT(32, "born", max_sweeps=8, inner=6),
               "ttn26": lambda: tt.TTN(26)})
# --- perception test: no features at all, the raw (clipped, padded) numbers of the 5 examples
RAW_W, RAW_CLIP = 9, 30
def raw_featurizer(cur, tgt):
    out = []
    for c, t in zip(cur, tgt):
        out += [len(c), len(t)]
        for lst in (c, t):
            out += [max(-RAW_CLIP, min(RAW_CLIP, v)) + RAW_CLIP + 1 for v in lst[:RAW_W]] + [0] * (RAW_W - min(len(lst), RAW_W))
    return tuple(out)
RAW_N = 5 * (2 + 2 * RAW_W)
PROTOS["raw"] = Proto("exec:raw", raw_featurizer, [2 * RAW_CLIP + 2] * RAW_N)
MODELS["gbtnum"] = lambda: lab.Boosted(numeric=RAW_N)
# --- tensor train with a few grammar features chosen by boosted-tree importance (set via env SEL="i,j,k")
if os.environ.get("SEL"):
    SEL = [int(x) for x in os.environ["SEL"].split(",")]
    PROTOS["sel"] = Proto("exec:s", lambda cur, tgt: tuple(lab.features(cur, tgt)) + tuple(autofeat.featurize(cur, tgt)[i] for i in SEL),
                          FEAT_CARD + [autofeat.CARDS[i] for i in SEL])
_rows, _fit = {}, {}


def rows(pk, tr=None, tag="ref"):
    if (pk, tag) not in _rows:
        _rows[(pk, tag)] = PROTOS[pk].dataset(tr or train) + PROTOS[pk].dataset(val)
    return _rows[(pk, tag)]


def fit(mk, pk, tr=None, tag="ref"):
    if (mk, pk, tag) not in _fit:
        X, y, Xv, yv = rows(pk, tr, tag)
        t0 = time.time()
        _fit[(mk, pk, tag)] = (MODELS[mk]().fit(X, y, Xv, yv, PROTOS[pk].cards), time.time() - t0)
    return _fit[(mk, pk, tag)][0]


def report(label, m, pk, **kw):
    cands, _, ss = evaluate(m, PROTOS[pk], test, B, **kw)
    c = np.array([x if x is not None else 10**9 for x in cands])
    rec = dict(regime=regime, exp=label, n_train=NTR, maxlen=MAXLEN, budget=B, long=round(100 * np.mean(c[ref_len >= 6] <= B), 1) if MAXLEN > 5 else None, solved100=round(100 * np.mean(c <= 100), 1), solved1000=round(100 * np.mean(c <= 1000), 1),
               len5=round(100 * np.mean(c[ref_len == 5] <= 1000), 1), median=float(np.median(np.minimum(c, B))), search_s=round(ss, 1))
    print(json.dumps(rec), flush=True)
    open("lab_dev3.jsonl", "a").write(json.dumps(rec) + "\n")


for e in exps:
    k, *a = e.split(":")
    if k == "base":            # base:<model>:<features>
        m = fit(a[0], a[1])
        if hasattr(m, "hist"):
            print("#  ", a[0], "params", m.n_params(), "fit_s", round(_fit[(a[0], a[1], "ref")][1]),
                  "loss history (sweep, train, val):", [(h[0], round(h[1], 3), round(h[2], 3)) for h in m.hist], flush=True)
        report(e, m, a[1])
    elif k == "importance":    # importance:<features>  -> top grammar features by boosted-tree gain
        m = fit("gbt", a[0])
        gain = m.bst.feature_importance("gain")
        g = gain[15:15 + len(autofeat.CARDS)]
        top = np.argsort(-g)[:9]
        print("#  top grammar features by gain:", [(int(i), autofeat.NAMES[i]) for i in top], flush=True)
        print("#  share of total gain: hand", round(gain[:15].sum() / gain.sum(), 3), "grammar", round(g.sum() / gain.sum(), 3),
              "history", round(gain[15 + len(autofeat.CARDS):].sum() / gain.sum(), 3), flush=True)
        print("SEL=" + ",".join(str(int(i)) for i in top), flush=True)
    elif k == "ens":           # ens:<features>:<m1+m2+...>
        report(e, lab.Ensemble([fit(m, a[0]) for m in a[1].split("+")]), a[0])
    elif k == "step":          # step:<model>:<features>:<cost>
        report(e, fit(a[0], a[1]), a[1], step_cost=float(a[2]))
    elif k == "stg":           # stg:<model>:<features>:<kappa>
        s = StepsToGo().fit(PROTOS[a[1]], train)
        report(e, fit(a[0], a[1]), a[1], stg=s, kappa=float(a[2]))
    elif k == "relabel":       # relabel:<model>:<features>:<rounds>
        tr, m = train, fit(a[0], a[1])
        for r in range(int(a[2])):
            t0 = time.time()
            tr, ch = relabel(m, PROTOS[a[1]], tr, 300)
            m = fit(a[0], a[1], tr, f"relabel{r}")
            print(f"#  relabel round {r+1}: {ch} programs replaced, mean length {np.mean([len(t['prog']) for t in tr]):.2f} "
                  f"(references {np.mean([len(t['prog']) for t in train]):.2f}), {time.time()-t0:.0f}s", flush=True)
            report(f"{e}@{r+1}", m, a[1])
