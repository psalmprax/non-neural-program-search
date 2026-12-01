"""Study 28, after the test (exploratory, no pass mark). Reads stored results; no search.
1. Each registered test for each run (order of the functions and its training seed) on its own.
2. The generated scorer against the plain search at equal executed lines, per vocabulary.
3. The scorers' held-out AUC per training seed, and how many of the 50 chosen relations recur over the seeds.
python3 check28.py -> results/check28.json"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "results")


def main():
    sys.argv = [sys.argv[0], "test28"]
    import analyze_study28 as A
    out = {"per run": {}, "equal lines": {}, "scorers": {}}
    data = {v: A.load(v) for v in A.VOCS}
    for t in A.REG["tests"]:
        ts, runs = data[t["voc"]]
        idx = [i for i, x in enumerate(ts) if len(x["prog"]) == t["length"]]
        b = tuple(t["budget"])
        r = []
        for k in range(3):
            d = np.array([float(A.hit(runs[t["a"]][i][k], b)) - float(A.hit(runs[t["b"]][i][k], b)) for i in idx])
            r.append(A.boot(d, 100 + k))
        signs = {("+" if lo > 0 else "-" if hi < 0 else "0") for _, lo, hi in r}
        out["per run"][t["id"]] = r
        print(f"{t['id']}: " + "  ".join(f"{m:+.1f} ({lo:+.1f} to {hi:+.1f})" for m, lo, hi in r) + ("   same direction" if len(signs) == 1 else "   differs: " + "".join(sorted(signs))))
    for voc in A.VOCS:
        ts, runs = data[voc]
        for L in sorted({len(t["prog"]) for t in ts}, reverse=True):
            idx = [i for i, x in enumerate(ts) if len(x["prog"]) == L]
            for b in (("exec", 10 ** 6), ("exec", 3 * 10 ** 6), ("exec", 10 ** 7), ("cpu", 1.0), ("cpu", 3.0)):
                for what in ("right", "fits"):
                    d = A.per_task(runs, "gen", idx, b, what) - A.per_task(runs, "plain", idx, b, what)
                    key = f"{voc} {L} lines, {A.bname(b)}, {what}: gen - plain"
                    out["equal lines"][key] = A.boot(d, 7)
                    print(key, out["equal lines"][key])
    for voc in A.VOCS:
        sets = []
        for s in A.REG["training_seeds"]:
            d = json.load(open(f"{RES}/select28_{voc}_{s}.json"))
            sets.append(set(d["selected"]))
            out["scorers"][f"{voc} seed {s}"] = {k: round(d[k], 3) for k in ("auc_full_pool", "auc_gen", "auc_uni")}
        out["scorers"][f"{voc}: relations chosen on all three seeds"] = len(sets[0] & sets[1] & sets[2])
    for s in A.REG["training_seeds"]:
        d = json.load(open(f"{RES}/pooled28_{s}.json"))
        out["scorers"][f"pooled seed {s}"] = {k: ({v: round(x, 3) for v, x in d[k].items()} if isinstance(d[k], dict) else d[k]) for k in d}
    print(json.dumps(out["scorers"], indent=1))
    json.dump(out, open(f"{RES}/check28.json", "w"), indent=1)


if __name__ == "__main__":
    main()
