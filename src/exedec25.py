"""Study 25, descriptive only: the two C arms on the benchmark's 6,000 tasks (study 24 searched them all, so this
is no test), next to study 24's learned arms from its stored results. Written after the registration; it reads
results only.  python3 exedec25.py  ->  results/exedec25_summary.json
"""
import collections
import glob
import json
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "results")


def main():
    ex = sum([json.load(open(f)) for f in sorted(glob.glob(f"{RES}/results25_exedec_1_*of*.json"))], [])
    s24 = collections.defaultdict(list)                        # study 24, matched condition: (arm, task) -> rows over seeds
    for f in sorted(glob.glob(f"{RES}/results24_test_matched_*_*of*.json")):
        r = json.load(open(f))
        for arm in ("none", "pairs"):
            for i, x in zip(r["idx"], r["arms"][arm]):
                s24[(arm, i)].append(x)
    E = {}
    groups = [(sp, lambda r, sp=sp: r["split"] == sp) for sp in sorted({r["split"] for r in ex})] + \
             [(f"all files, {L} lines", lambda r, L=L: r["len"] == L) for L in (1, 2, 3, 4, 5)] + [("all files", lambda r: True)]
    for gname, cond in groups:
        rs = [r for r in ex if cond(r)]
        row = {"tasks": len(rs)}
        for arm in ("bu", "exact"):
            for kind, b in (("exec", 10 ** 4), ("exec", 10 ** 5), ("cpu", 0.077), ("cpu", 0.31), ("cpu", 1.0)):
                ok = [bool(r[arm]["right"]) and (r[arm]["exec_fit"] <= b if kind == "exec" else r[arm]["cpu"] <= b) for r in rs]
                row[f"{arm} {kind} {b:g}"] = round(100 * float(np.mean(ok)), 1)
            row[f"{arm} fits 1s"] = round(100 * float(np.mean([r[arm]["lines"] is not None for r in rs])), 1)
        for arm in ("none", "pairs"):
            v = [np.mean([bool(x["right"]) and x["cands"] <= 10000 for x in s24[(arm, r["i"])]]) for r in rs]
            w = [np.mean([bool(x["right"]) and x["cpu"] is not None and x["cpu"] <= 0.077 for x in s24[(arm, r["i"])]]) for r in rs]
            row[f"study 24 {arm} exec 10000"] = round(100 * float(np.mean(v)), 1)
            row[f"study 24 {arm} search 0.077"] = round(100 * float(np.mean(w)), 1)
        E[gname] = row
    gate = collections.Counter(("shorter" if r["exact"]["lines"] < r["len"] else "same") if r["exact"]["lines"] else "none within 1 s"
                               for r in ex if r["len"] <= 4)
    longer = sum(1 for r in ex if r["exact"]["lines"] and r["exact"]["lines"] > r["len"])
    out = {"tasks": len(ex), "by group": E, "exact search against the reference length (1-4-line tasks)": dict(gate), "exact longer than the reference": longer}
    json.dump(out, open(f"{RES}/exedec25_summary.json", "w"), indent=1)
    for g, row in E.items():
        print(f"{g:28s} n {row['tasks']:4d} | bu 0.077s {row['bu cpu 0.077']:5.1f} 0.31s {row['bu cpu 0.31']:5.1f} 1s {row['bu cpu 1']:5.1f} 1e4 {row['bu exec 10000']:5.1f}"
              f" | exact 0.31s {row['exact cpu 0.31']:5.1f} 1s {row['exact cpu 1']:5.1f} | study 24 pairs 1e4 {row['study 24 pairs exec 10000']:5.1f} search 0.077s {row['study 24 pairs search 0.077']:5.1f}")
    print("exact against the reference length (1-4 lines):", dict(gate), "longer:", longer)


if __name__ == "__main__":
    main()
