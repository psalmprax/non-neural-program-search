"""Dev-seed diagnostics: capacity and optimiser checks for the tensor network, plus budget profile."""
import paths  # results are read from and written to ../results
import sys
import time
import numpy as np
from dsl import make_dataset, FEAT_CARD, V, MAXLEN
from chain import Chain
from proposers import MLPProposer, Uniform, make_batch, bits_per_program, run_search

regime = sys.argv[1]
ntr = int(sys.argv[2])
jobs = sys.argv[3].split(",")
train = make_dataset(ntr, regime, 100)
val = make_dataset(1500, regime, 101)
test = make_dataset(150, regime, 102)
Btr, Bva = make_batch(train), make_batch(val)
print(f"regime={regime} n_train={ntr} cfgs={Btr.ncfg}", flush=True)
BUD = [10, 30, 100, 300, 1000, 3000]


def report(name, p):
    bits = bits_per_program(p, val[:600])
    cands, _, secs = run_search(p, test, 3000)
    prof = [sum(1 for c in cands if c is not None and c <= b) for b in BUD]
    print(f"  {name:22s} bits {bits:6.2f} | solved@{BUD} = {prof} of {len(test)} | {secs:5.1f}s", flush=True)


for job in jobs:
    kind, *args = job.split(":")
    t = time.time()
    if kind == "blind":
        report("blind", Uniform())
    elif kind == "born":
        chi, steps = int(args[0]), int(args[1]) if len(args) > 1 else 2
        encoder = args[2] if len(args) > 2 else "mps"
        m = Chain(FEAT_CARD, V, MAXLEN, chi, "born", seed=0, encoder=encoder)
        h = m.fit_sweeps(Btr, Bva, steps=steps, max_sweeps=150, patience=6)
        best = min(h, key=lambda x: x[2])
        print(f"born chi={chi} steps={steps} enc={encoder}: {len(h)} sweeps {time.time()-t:.0f}s params {m.n_params()} "
              f"train {best[1]/np.log(2):.2f} val {best[2]/np.log(2):.2f} bits(padded)", flush=True)
        report(f"born_tn chi={chi}", m)
    elif kind == "fborn":
        from fchain import FChain
        chi = int(args[0])
        m = FChain(FEAT_CARD, V, MAXLEN, chi, seed=0)
        h = m.fit_sweeps(FChain.index(Btr), FChain.index(Bva), max_sweeps=int(args[1]) if len(args) > 1 else 80, patience=6)
        best = min(h, key=lambda x: x[2])
        print(f"factored born chi={chi}: {len(h)} sweeps {time.time()-t:.0f}s ({(time.time()-t)/len(h):.1f}s/sweep) params {m.n_params()} "
              f"train {best[1]/np.log(2):.2f} val {best[2]/np.log(2):.2f} bits(padded)", flush=True)
        report(f"born_tn_factored chi={chi}", m)
    elif kind == "adam":
        chi, lr = int(args[0]), float(args[1])
        m = Chain(FEAT_CARD, V, MAXLEN, chi, "born", seed=0)
        h = m.fit_adam(Btr, Bva, lr=lr, max_iters=1500, patience=100)
        best = min(h, key=lambda x: x[2])
        print(f"born-adam chi={chi} lr={lr}: {h[-1][0]} iters {time.time()-t:.0f}s "
              f"train {best[1]/np.log(2):.2f} val {best[2]/np.log(2):.2f} bits(padded)", flush=True)
        report(f"born_adam chi={chi}", m)
    elif kind == "nonneg":
        chi, lr = int(args[0]), float(args[1])
        m = Chain(FEAT_CARD, V, MAXLEN, chi, "nonneg", seed=0)
        h = m.fit_adam(Btr, Bva, lr=lr, max_iters=1500, patience=100)
        best = min(h, key=lambda x: x[2])
        print(f"nonneg chi={chi} lr={lr}: {h[-1][0]} iters {time.time()-t:.0f}s "
              f"train {best[1]/np.log(2):.2f} val {best[2]/np.log(2):.2f} bits(padded)", flush=True)
        report(f"nonneg chi={chi}", m)
    elif kind == "mlp":
        hid = tuple(int(a) for a in args)
        m = MLPProposer(hidden=hid, seed=0)
        h = m.fit(train, val)
        print(f"mlp {hid}: {len(h)} epochs {time.time()-t:.0f}s params {m.n_params()}", flush=True)
        report(f"neural_mlp {hid}", m)
