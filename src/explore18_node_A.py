"""Exploratory, after the registered test of study 18 on program text: the final setting with mixer weights that
also depend on the bits of the character decided so far (node_mixer). Chosen on validation (1.1355 -> 1.1121)."""
import json, os
os.environ.setdefault("TN_MAXLEN", "7")
import numpy as np
import run18 as R

D = R.load("A")
test = D["test"]
real, units = test >= 0, R.units_A(test)
out, fit_s, mem, m = R.cm_A({**R.CM_A, "node_mixer": True}, D)
val = float(out["val"][D["val"] >= 0].mean() / R.LN2)
nats, hit = R.cm_top1(m, test)
m.close()
z = np.load(os.path.join(R.CACHE, "A_test_nats.npz"))
res = {"val_bits": val, "test_bits": float(nats[real].mean() / R.LN2), "top1": float(hit[real].mean()), "fit_s": fit_s, "tables_mb": mem}
for other in ("cm", "kn", "gru"):
    mean, lo, hi = R.boot((z[other] - nats)[real], units[real])
    res[f"gain_vs_{other}"] = [mean, lo, hi]
np.save(os.path.join(R.CACHE, "A_test_nats_node.npy"), nats)
json.dump(res, open(os.path.join(R.RES, "results18_explore_node_A.json"), "w"), indent=1)
print(res)
