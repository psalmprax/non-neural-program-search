"""Development: how small can the hand-supplied kit be? (dev seed 100, list language)
Usage: python3 fs_dev2.py <configs: kind:profile:depth[:top_mi[:K]],...> [n_train]"""
import paths  # results are read from and written to ../results
import sys, time
import numpy as np
import featsynth as FS
from dsl import make_dataset, NPRIM
import lab
from lab import Proto, evaluate

ntr = int(sys.argv[2]) if len(sys.argv) > 2 else 5000
train, val, test = make_dataset(ntr, "uniform", 1001), make_dataset(1500, "uniform", 1002), make_dataset(300, "uniform", 1003)
L = np.array([len(t["prog"]) for t in test])
kits = {}
for cfg in sys.argv[1].split(","):
    p = cfg.split(":")
    kind, profile, depth = p[0], p[1], int(p[2])
    top_mi = int(p[3]) if len(p) > 3 else 300
    K = int(p[4]) if len(p) > 4 else 120
    if depth not in kits:
        kits[depth] = FS.list_kit(depth)
    kit = kits[depth]
    mk = lambda F: Proto("exec:fs", lambda cur, tgt: F([cur], tgt), F.cards)
    sel, log = FS.select(train[:2500], kit, kind, mk, NPRIM, 2, K=K, top_mi=top_mi, profile=profile)
    F = FS.Featurizer(sel, kit)
    proto = mk(F)
    t0 = time.time()
    X, y = proto.dataset(train); Xv, yv = proto.dataset(val)
    rs = time.time() - t0
    m = lab.Boosted().fit(X, y, Xv, yv, proto.cards)
    cands, _, ss = evaluate(m, proto, test, 1000)
    c = np.array([x if x is not None else 10**9 for x in cands])
    print(f"{cfg:26s} transforms {len(kit.fn):4d} pool {log['pool']:5d} (pool {log['pool_s']:.0f}s, select {log['select_s']:.0f}s) -> {log['selected']} feats | "
          f"@100 {np.mean(c<=100):.3f} @1000 {np.mean(c<=1000):.3f} long {np.mean(c[L>=5]<=1000):.3f} | {1e6*rs/(len(y)+len(yv)):.0f} us/row, "
          f"search {ss:.1f}s ({1e6*ss/sum(min(x, 1000) for x in c):.0f} us/cand)", flush=True)
    print("#    top:", "; ".join(log["top"][:8]), flush=True)
