"""Study 27, after the test (exploratory, no pass mark). Reads stored results; no search.
1. Each registered test for each run (order of the functions and its training seed) on its own.
2. Generated against hand-written relations at equal executed lines, and among fits.
3. The relations chosen per training seed, and each scorer's held-out AUC.
python3 check27.py -> results/check27.json"""
import collections
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "results")


def main():
    sys.argv = [sys.argv[0], "test27"]
    import analyze_study27 as A
    ts, runs = A.load()
    out = {"per run": {}, "equal lines": {}, "relations": {}}
    for t in A.REG["tests"]:
        idx = [i for i, x in enumerate(ts) if x["split"] == t["split"] and len(x["prog"]) == t["length"]]
        b, what = tuple(t["budget"]), t.get("what_measured", "right")
        r = []
        for k in range(3):
            d = np.array([float(A.hit(runs[t["a"]][i][k], b, what)) - float(A.hit(runs[t["b"]][i][k], b, what)) for i in idx])
            r.append(A.boot(d, 100 + k))
        signs = {("+" if lo > 0 else "-" if hi < 0 else "0") for _, lo, hi in r}
        out["per run"][t["id"]] = r
        print(f"{t['id']}: " + "  ".join(f"{m:+.1f} ({lo:+.1f} to {hi:+.1f})" for m, lo, hi in r) + ("   same direction" if len(signs) == 1 else "   differs: " + "".join(sorted(signs))))
    for cell in ("bench 6", "habits 6", "bench 5"):
        idx = [i for i, x in enumerate(ts) if f"{x['split']} {len(x['prog'])}" == cell]
        for b in (("exec", 10 ** 6), ("exec", 3 * 10 ** 6), ("exec", 10 ** 7), ("cpu", 1.0)):
            for what in ("right", "fits"):
                d = A.per_task(runs, "val_gen", idx, b, what) - A.per_task(runs, "val_hand", idx, b, what)
                key = f"{cell}, {A.bname(b)}, {what}: val_gen - val_hand"
                out["equal lines"][key] = A.boot(d, 7)
                print(key, out["equal lines"][key])
    names, sets = {}, {}
    for s in (27, 28, 29):
        d = json.load(open(f"{RES}/select27_{s}.json"))
        h = json.load(open(f"{RES}/scorer26_{s}.json"))
        sets[s] = set(d["selected"])
        names.update(dict(zip(d["selected"], d["names"])))
        out["relations"][f"seed {s}"] = {"auc hand": round(h["auc_heldout"], 3), "auc gen": round(d["auc_gen"], 3), "auc genx": round(d["auc_genx"], 3),
                                         "auc all 292": round(d["auc_full_pool"], 3)}
    common = sets[27] & sets[28] & sets[29]
    kinds = collections.Counter(" ".join(names[j].split(" ")[1:-1]) if "(target)" in names[j] else names[j] for j in common)
    out["relations"]["chosen on all three seeds"] = sorted(names[j] for j in common)
    out["relations"]["on target passed through a function, of those"] = sum("(target)" in names[j] for j in common)
    print("chosen on all three seeds:", len(common), "; through a function:", out["relations"]["on target passed through a function, of those"])
    print(out["relations"])
    json.dump(out, open(f"{RES}/check27.json", "w"), indent=1)


if __name__ == "__main__":
    main()
