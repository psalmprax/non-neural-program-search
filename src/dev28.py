"""Study 28, development estimates of the registered tests: the registered arms mapped to development batch b
(zref -3), plain from batch a; seed 100, 60 tasks per cell, one run. python3 dev28.py
-> results/summary_study28_dev_estimates.json"""
import json
import os
import sys

sys.argv = [sys.argv[0], "dev"]
import analyze_study28 as A  # noqa: E402

MAP = {"plain": "plain", "gen": "gen@z-3#b", "uni": "uni@z-3#b", "uni_pool": "uni_pool@z-3#b", "uni_loo": "uni_loo@z-3#b"}


def main():
    out = {}
    data = {v: A.load(v) for v in A.VOCS}
    for t in A.REG["tests"]:
        ts, runs = data[t["voc"]]
        idx = [i for i, x in enumerate(ts) if len(x["prog"]) == t["length"]]
        d = A.per_task(runs, MAP[t["a"]], idx, tuple(t["budget"])) - A.per_task(runs, MAP[t["b"]], idx, tuple(t["budget"]))
        out[t["id"]] = {"what": t["what"], "tasks": len(idx), "difference and interval": A.boot(d, 1)}
        print(t["id"], out[t["id"]])
    json.dump(out, open(os.path.join(A.RES, "summary_study28_dev_estimates.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
