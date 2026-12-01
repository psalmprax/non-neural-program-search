"""Study 29 development: searches that run out without a fit, and copies of values found again with other lines.
For the first 30 development tasks of each cell, plain and gen, order 1, 3 CPU seconds, store modes 0-3 (0: study
28's, the first derivation of a value is kept; 1: also a copy when found again with fewer lines; 2: also with as
many but other lines; 3: whenever its lines differ). python3 dupl29.py <voc> -> results/dupl29_<voc>.json"""
import json
import sys

import run29
import vocab
import xe


def main(voc):
    V = run29.V_(voc)
    E = xe.Engine(V)
    E.set_lazy(True)
    A = run29.Arms(E, voc, 100)
    ts = run29.load_tasks(voc, "dev")
    out = {}
    for L in run29.cells(voc):
        idx = [i for i, t in enumerate(ts) if len(t["prog"]) == L][:30]
        for arm in ("plain", "gen"):
            for d in (0, 1, 2, 3):
                E.set_dupl(d)
                right = ran = 0
                cpu, copies, values = [], 0, 0
                for i in idx:
                    if arm == "gen":
                        A.scorer("gen")
                    r = E.search(ts[i], model=arm == "gen", zref=-3, maxl=L, time_limit=3.0, perm=vocab.order(V, 1))
                    ok = r["prog"] is not None and vocab.right_on(V, ts[i], r["prog"], run29.fresh(V, ts[i], i))
                    right += ok; ran += r["ran_out"]; copies += r["copies"]; values += r["values"]
                    if ok:
                        cpu.append(r["cpu"])
                res = {"tasks": len(idx), "right in 3 s": right, "right in 1 s": sum(c <= 1 for c in cpu), "right in 0.31 s": sum(c <= 0.31 for c in cpu),
                       "ran out": ran, "copies (mean)": copies // len(idx), "values (mean)": values // len(idx)}
                out[f"{L} {arm} store {d}"] = res
                print(voc, L, arm, d, res, flush=True)
        E.set_dupl(0)
    json.dump(out, open(f"{run29.RES}/dupl29_{voc}.json", "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1])
