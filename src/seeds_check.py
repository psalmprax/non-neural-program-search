"""Do the registered tests of studies 25 and 26 hold for each training seed (or run) on its own? (30 November 2026,
after an outside rating noted that the intervals resample tasks only.) Reads stored results; no search.
python3 seeds_check.py  ->  results/seeds_check.json"""
import json
import os
import sys

import numpy as np

def main():                                                   # nothing runs on import (30 November); the output is unchanged
    HERE = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, HERE)
    sys.argv = [sys.argv[0]]
    import analyze_study25 as A25  # noqa: E402
    import analyze_study26 as A26  # noqa: E402


    def per_run(A, runs, arm, idx, budget, what, k, budget_b=None):
        def hit(x, b):
            return A.hit(arm, x, b, what) if A is A25 else A.hit(x, b, what)
        return np.array([float(hit(runs[arm][i][k], budget)) for i in idx])


    def one(A, ts, runs, t, nruns):
        idx = [i for i, x in enumerate(ts) if x["split"] == t["split"] and len(x["prog"]) == t["length"] and all(i in runs[a] for a in A.ARMS)]
        b = tuple(t["budget"]); b2 = tuple(t["budget_b"]) if t.get("budget_b") else b
        what = t.get("what_measured", "right")
        out = []
        for k in range(nruns):
            if A is A25:
                ha = np.array([float(A.hit(t["a"], runs[t["a"]][i][k], b, what)) for i in idx])
                hb = np.array([float(A.hit(t["b"], runs[t["b"]][i][k], b2, what)) for i in idx])
            else:
                ha = np.array([float(A.hit(runs[t["a"]][i][k], b, what)) for i in idx])
                hb = np.array([float(A.hit(runs[t["b"]][i][k], b2, what)) for i in idx])
            out.append(A.boot(ha - hb, 100 + k) if A is A26 else A.boot(ha - hb, seed=100 + k))
        return out


    res = {}
    for A, name in ((A25, "study 25"), (A26, "study 26")):
        loaded = A.load()
        ts, runs = loaded[0], loaded[1]
        for t in A.REG["tests"]:
            r = one(A, ts, runs, t, 3)
            res[f"{name} {t['id']}"] = r
            signs = {("+" if lo > 0 else "-" if hi < 0 else "0") for _, lo, hi in r}
            print(f"{name} {t['id']}: " + "  ".join(f"{m:+.1f} ({lo:+.1f} to {hi:+.1f})" for m, lo, hi in r) + ("   SAME DIRECTION" if len(signs) == 1 else "   differs: " + "".join(sorted(signs))))
    json.dump(res, open(os.path.join(HERE, "..", "results", "seeds_check.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
