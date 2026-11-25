"""Development run on DEV seeds only (>= 100). Used to debug and to fix optimiser settings.
Final experiments use seeds 0-2, which this script never touches."""
import paths  # results are read from and written to ../results
import sys
import time
import numpy as np
from dsl import make_dataset, FEAT_CARD, V, MAXLEN
from chain import Chain
from proposers import MLPProposer, Uniform, make_batch, bits_per_program, run_search

regime = sys.argv[1] if len(sys.argv) > 1 else "idiom"
ntr = int(sys.argv[2]) if len(sys.argv) > 2 else 6000
chi = int(sys.argv[3]) if len(sys.argv) > 3 else 16
what = sys.argv[4] if len(sys.argv) > 4 else "born,mlp,nonneg,adam"

train = make_dataset(ntr, regime, 100)
val = make_dataset(1500, regime, 101)
test = make_dataset(100, regime, 102)
Btr, Bva = make_batch(train), make_batch(val)
print(f"regime={regime} n_train={ntr} distinct feature configs={Btr.ncfg} chi={chi}", flush=True)
props = {"blind": Uniform()}
if "born" in what:
    t = time.time()
    m = Chain(FEAT_CARD, V, MAXLEN, chi, "born", seed=0)
    h = m.fit_sweeps(Btr, Bva, verbose=True)
    print(f"born sweeps: {len(h)} sweeps, {time.time()-t:.0f}s, params {m.n_params()}", flush=True)
    props["born_tn"] = m
if "adam" in what:
    t = time.time()
    m2 = Chain(FEAT_CARD, V, MAXLEN, chi, "born", seed=0)
    h = m2.fit_adam(Btr, Bva, verbose=False)
    print(f"born adam (diagnostic): {h[-1][0]} iters, {time.time()-t:.0f}s, best val {min(x[2] for x in h):.4f}", flush=True)
    props["born_tn_adam"] = m2
if "nonneg" in what:
    t = time.time()
    m3 = Chain(FEAT_CARD, V, MAXLEN, chi, "nonneg", seed=0)
    h = m3.fit_adam(Btr, Bva, verbose=False)
    print(f"nonneg adam: {h[-1][0]} iters, {time.time()-t:.0f}s, best val {min(x[2] for x in h):.4f}", flush=True)
    props["nonneg_chain"] = m3
if "mlp" in what:
    t = time.time()
    mlp = MLPProposer(seed=0)
    h = mlp.fit(train, val)
    print(f"mlp: {len(h)} epochs, {time.time()-t:.0f}s, params {mlp.n_params()}", flush=True)
    props["neural_mlp"] = mlp
print("\nheld-out bits/program (lower is better) and search with budget 3000 on 100 dev tasks:")
for name, p in props.items():
    bits = bits_per_program(p, val[:500])
    cands, _, secs = run_search(p, test, 3000)
    solved = [c for c in cands if c is not None]
    med = np.median([c if c is not None else 3000 for c in cands])
    print(f"  {name:14s} bits {bits:6.2f} | solved {len(solved):3d}/100 | median candidates {med:6.0f} | {secs:5.1f}s", flush=True)
