"""Study 14, offline analysis (Q1, Q2, Q5): bits per token of held-out solved programs, pools 10-14, paired
bootstrap over test programs (resampled within pools). Writes summary14_offline.json.

Q1: complex Kraus (D=8) vs real Kraus at about equal parameters (D=11); secondary pair D=4 complex vs D=6 real.
Q2: complex Kraus (D=8) vs the best classical model on the development pool (Kneser-Ney 4-gram, fewer parameters).
Q5: DMRG-trained MPS (bond dimension 16) vs complex Kraus (D=8).
Study 15: H6a, the 4-gram & Kraus (4 operators per symbol, D=12) geometric-mean ensemble vs the 4-gram;
H6b, that Kraus model (a locally purified state) alone vs the 4-gram. Same rules.
PASS if the first model predicts better (lower end of the 95% interval of the bits-per-token gain above 0);
FAIL if it predicts worse on average; otherwise INCONCLUSIVE. Fixed before the pools were scored."""
import paths  # results are read from and written to ../results
import json

import numpy as np

R = json.load(open("results14_offline.json"))
pools = sorted(R, key=int)
tok = {p: np.array(R[p]["test_tokens"]) for p in pools}
T = sum(t.sum() for t in tok.values())
models = [m for m in R[pools[0]]["models"] if all(m in R[p]["models"] for p in pools)]
lp = {m: {p: np.array(R[p]["models"][m]["logprob"]) for p in pools} for m in models}
rng = np.random.default_rng(0)
idx = {p: rng.integers(0, len(tok[p]), (10000, len(tok[p]))) for p in pools}


def bits(m):
    return -sum(lp[m][p].sum() for p in pools) / T / np.log(2)


def gain(a, b):
    """bits per token saved by a over b, with a 95% interval."""
    d = {p: (lp[a][p] - lp[b][p]) / np.log(2) for p in pools}
    est = sum(d[p].sum() for p in pools) / T
    bs = sum(d[p][idx[p]].sum(1) for p in pools) / sum(tok[p][idx[p]].sum(1) for p in pools)
    return float(est), float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))


def verdict(g):
    return "PASS" if g[1] > 0 else ("FAIL" if g[0] < 0 else "INCONCLUSIVE")


print(f"{sum(len(t) for t in tok.values())} held-out programs, {T} scored tokens, pools {pools}")
summ = {"bits": {}, "params": {}}
for m in sorted(models, key=bits):
    par = int(np.mean([R[p]["models"][m]["n_params"] for p in pools]))
    print(f"{m:9s} {bits(m):.3f} bits/token   parameters {par:6d}   per pool {[round(float(-lp[m][p].sum() / tok[p].sum() / np.log(2)), 3) for p in pools]}")
    summ["bits"][m], summ["params"][m] = bits(m), par
tests = {"Q1 complex D=8 vs real D=11": ("kraus8c", "kraus11r"), "Q1b complex D=4 vs real D=6": ("kraus4c", "kraus6r"),
         "Q2 complex Kraus D=8 vs Kneser-Ney 4-gram": ("kraus8c", "kn4"), "Q5 MPS (DMRG, chi 16) vs complex Kraus D=8": ("mps16", "kraus8c"),
         "mixed (2 operators) vs pure, D=8": ("kraus8c2", "kraus8c"), "recurrent net vs Kneser-Ney 4-gram": ("gru32", "kn4"),
         "H6a (study 15) 4-gram & Kraus 4 operators D=12 vs 4-gram": ("kn4&kraus12c4:geo", "kn4"),
         "H6b (study 15) Kraus 4 operators D=12 (purified) vs 4-gram": ("kraus12c4", "kn4"),
         "4-gram & recurrent net vs 4-gram (neural reference)": ("kn4&gru32:geo", "kn4")}
for name, (a, b) in tests.items():
    if a in lp and b in lp:
        g = gain(a, b)
        v = verdict(g) if name.startswith(("Q", "H6")) else ""
        print(f"{name}: {g[0]:+.3f} bits/token ({g[1]:+.3f} to {g[2]:+.3f}) {v}")
        summ[name] = {"gain": g, "verdict": v}
if "mps16" in models:
    print("MPS entanglement entropy across cuts (bits), per pool:", [[round(e, 2) for e in R[p]["models"]["mps16"]["entropy"]] for p in pools])
    print("MPS sweeps used:", [R[p]["models"]["mps16"]["sweeps"] for p in pools])
json.dump(summ, open("summary14_offline.json", "w"), indent=1)
