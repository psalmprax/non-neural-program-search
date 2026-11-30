"""Exploratory, after study 24 (30 November 2026): what the STORED results of study 24 say about three questions
raised by outside reviews. No search is run here and no task of the benchmark is searched again: the script reads
results/results24_test_*.json and the tasks' reference programs.

  1. On the tasks that the system fits but gets wrong: is the program it returns shorter than the reference
     program, as long, or longer? (Would "search on for a shorter program" help?)
  2. Tasks whose reference program leaves one of the two inputs unread (this project's generator makes none): are
     they solved less often than comparable tasks?
  3. The shape of the benchmark's reference programs: how many 5-line programs end in a line that combines two
     results of at most two lines each (the shape a complete table of 2-line values plus one last line reaches)?
  4. Tasks with an output equal to one of the inputs (this project's generator makes none): solved less often?
  5. On tasks with an unread input: do the wrong programs read the input that the reference program leaves alone?

Usage: python3 explore25_stored.py        -> results/explore25_stored.json
"""
import collections, glob, json, os, pickle
import numpy as np

import deepcoder as DC
import run24 as R24

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "results")
REG = json.load(open(os.path.join(HERE, "..", "docs", "prereg_study24.json")))
BUDGET = 10000
CONDS, ARMS = ["zero", "matched"], ["none", "pairs", "gen"]
FILES = ["NONE", "LENGTH_GENERALIZATION", "COMPOSE_DIFFERENT_CONCEPTS", "SWITCH_CONCEPT_ORDER", "COMPOSE_NEW_OP", "ADD_OP_FUNCTIONALITY", "OWN"]


def load():
    R24.bench()
    ts = pickle.load(open(f"{R24.CACHE}/tasks24_test.pkl", "rb"))
    runs = {}
    for c in CONDS:
        for s in REG["seeds"][c]:
            for f in sorted(glob.glob(f"{RES}/results24_test_{c}_{s}_*of*.json")):
                r = json.load(open(f))
                for j, i in enumerate(r["idx"]):
                    for k in ARMS:
                        runs.setdefault((c, k), {}).setdefault(i, []).append(r["arms"][k][j])
    return ts, runs


def supports(task):
    """For every line of the reference program: the set of lines it needs (itself included)."""
    n_in, sup = len(task["sig"]), []
    for f, args in task["prog"]:
        s = {len(sup)}
        for a in args:
            if a >= n_in:
                s |= sup[a - n_in]
        sup.append(s)
    return sup


def shape(task):
    """Of the last line: how many arguments are computed results, and how many lines each of them needs."""
    n_in, sup = len(task["sig"]), supports(task)
    args = task["prog"][-1][1]
    sizes = sorted((len(sup[a - n_in]) for a in args if a >= n_in), reverse=True)
    return tuple(sizes), len(args)


def unused_input(task):
    used = {a for _, args in task["prog"] for a in args}
    return any(j not in used for j in range(len(task["sig"])))


def main():
    ts, runs = load()
    out = {"note": "read from the stored results of study 24; no search was run"}
    split = np.array([t["split"] for t in ts]); L = np.array([len(t["prog"]) for t in ts])
    bench = split != "OWN"

    # ---- 1. length of the returned program against the reference, by right and wrong
    print("1. Returned program against the reference program (every training seed counted; fits within 10,000 candidates)")
    out["lengths"] = {}
    for c, k in (("matched", "pairs"), ("zero", "pairs"), ("matched", "none")):
        for name, mask in (("benchmark", bench), ("own tasks", ~bench)):
            for ln in (2, 3, 4, 5):
                cnt = collections.Counter()
                for i in np.where(mask & (L == ln))[0]:
                    for x in runs[(c, k)][i]:
                        if x["prog"] is None or x["cands"] > BUDGET:
                            continue
                        d = len(x["prog"]) - ln
                        cnt[("shorter" if d < 0 else "same length" if d == 0 else "longer", "right" if x["right"] else "wrong")] += 1
                tot = sum(cnt.values())
                if not tot:
                    continue
                row = {f"{a}, {b}": cnt[(a, b)] for a in ("shorter", "same length", "longer") for b in ("right", "wrong")}
                row["fits"] = tot
                out["lengths"][f"{c} {k} | {name} | {ln} lines"] = row
                print(f"   {c:7s} {k:5s} {name:9s} {ln} lines: fits {tot:5d} | " + " | ".join(
                    f"{a}: {cnt[(a,'right')]+cnt[(a,'wrong')]:4d} ({100*cnt[(a,'wrong')]/max(cnt[(a,'right')]+cnt[(a,'wrong')],1):3.0f}% wrong)" for a in ("shorter", "same length", "longer")))

    # ---- 2. an input that the reference program does not read
    print("\n2. Tasks with an input the reference program does not read (matched training, share right; mean over seeds)")
    un = np.array([unused_input(t) for t in ts]); two = np.array([len(t["sig"]) == 2 for t in ts])
    sig = np.array(["".join(t["sig"]) for t in ts])

    def rate(c, k, mask, what="right"):
        v = []
        for i in np.where(mask)[0]:
            xs = runs[(c, k)][i]
            v.append(np.mean([(x["prog"] is not None and x["cands"] <= BUDGET and (what == "fits" or bool(x["right"]))) for x in xs]))
        return float(np.mean(v)) if v else float("nan"), len(v)

    out["unused_input"] = {"share_of_tasks": {f: float(un[split == f].mean()) for f in FILES}, "rows": []}
    print("   share of tasks with an unread input: " + ", ".join(f"{f} {100*un[split == f].mean():.0f}%" for f in FILES))
    groups = [("one input", ~two), ("two inputs, both read", two & ~un), ("two inputs, one unread", two & un)]
    for f in ("NONE", "LENGTH_GENERALIZATION", "all six files"):
        fm = bench if f == "all six files" else split == f
        for ln in (1, 2, 3, 4, 5):
            m = fm & (L == ln)
            if not m.any():
                continue
            cells = []
            for gname, g in groups:
                row = {"file": f, "lines": ln, "group": gname, "n": int((m & g).sum())}
                for c, k in (("matched", "none"), ("matched", "pairs"), ("zero", "pairs")):
                    row[f"{c} {k} right"], _ = rate(c, k, m & g)
                    row[f"{c} {k} fits"], _ = rate(c, k, m & g, "fits")
                out["unused_input"]["rows"].append(row)
                cells.append(f"{gname}: n {row['n']:4d}, guide {100*row['matched none right']:5.1f}, pairs {100*row['matched pairs right']:5.1f} (fits {100*row['matched pairs fits']:5.1f})")
            print(f"   {f:22s} {ln} lines | " + " | ".join(cells))
    # the same comparison with the program length held equal: weighted by the smaller group's lengths
    for f in ("NONE", "all six files"):
        fm = bench if f == "all six files" else split == f
        for c, k in (("matched", "pairs"), ("zero", "pairs"), ("matched", "none")):
            d, w = [], []
            for ln in (1, 2, 3, 4, 5):
                a, b = fm & (L == ln) & two & un, fm & (L == ln) & two & ~un
                if a.sum() >= 5 and b.sum() >= 5:
                    d.append(rate(c, k, a)[0] - rate(c, k, b)[0]); w.append(min(a.sum(), b.sum()))
            diff = float(np.average(d, weights=w))
            out["unused_input"][f"{f} | {c} {k} | unread minus both read, equal length"] = diff
            print(f"   {f:14s} {c:7s} {k:5s}: one unread minus both read, at equal program length: {100*diff:+.1f} points")
            # against tasks with one list input only (asked by the review of 30 November: the two-input tasks that read
            # both inputs are a hard group)
            one_l = np.array([tuple(t["sig"]) == (DC.L_,) for t in ts])
            d, w = [], []
            for ln in (1, 2, 3, 4, 5):
                a, b = fm & (L == ln) & two & un, fm & (L == ln) & one_l
                if a.sum() >= 5 and b.sum() >= 5:
                    d.append(rate(c, k, a)[0] - rate(c, k, b)[0]); w.append(min(a.sum(), b.sum()))
            diff = float(np.average(d, weights=w))
            out["unused_input"][f"{f} | {c} {k} | unread minus one list input, equal length"] = diff
            print(f"   {f:14s} {c:7s} {k:5s}: one unread minus a single list input, at equal program length: {100*diff:+.1f} points")

    # ---- 3. shapes of the benchmark's reference programs
    print("\n3. Shape of the benchmark's reference programs: the last line")
    out["shapes"] = {}
    for f in ("NONE", "LENGTH_GENERALIZATION", "all six files"):
        fm = bench if f == "all six files" else split == f
        for ln in (3, 4, 5):
            idx = np.where(fm & (L == ln))[0]
            if not len(idx):
                continue
            cnt = collections.Counter(shape(ts[i])[0] for i in idx)
            within2 = sum(v for s, v in cnt.items() if all(x <= 2 for x in s))
            row = {"n": int(len(idx)), "last line reads only results of at most 2 lines (or inputs)": within2 / len(idx),
                   "by sizes of the computed arguments of the last line": {str(list(s)): v for s, v in sorted(cnt.items(), key=lambda z: -z[1])}}
            for c, k in (("matched", "pairs"), ("matched", "none")):
                a = [i for i in idx if all(x <= 2 for x in shape(ts[i])[0])]
                b = [i for i in idx if not all(x <= 2 for x in shape(ts[i])[0])]
                ma, mb = np.zeros(len(ts), bool), np.zeros(len(ts), bool)
                ma[a] = True; mb[b] = True
                row[f"{c} {k} right, that shape"] = rate(c, k, ma)[0]
                row[f"{c} {k} right, other shapes"] = rate(c, k, mb)[0]
            out["shapes"][f"{f} | {ln} lines"] = row
            print(f"   {f:22s} {ln} lines (n {len(idx):4d}): last line reads only inputs and results of <= 2 lines: {100*within2/len(idx):5.1f}%"
                  f" | solved right there / elsewhere (pairs): {100*row['matched pairs right, that shape']:.1f} / {100*row['matched pairs right, other shapes']:.1f}"
                  f" | shapes {dict(sorted(((str(list(s)), v) for s, v in cnt.items()), key=lambda z: -z[1]))}")

    # ---- 4. an output equal to one of the inputs, at equal program length
    print("\n4. Tasks with an output equal to one of the inputs (share right, at equal program length)")
    eq = np.array([any(o == x for ins, o in zip(t["ins"], t["outs"]) for x in ins) for t in ts])
    out["output_equal_to_input"] = {"share_of_tasks": {f: float(eq[split == f].mean()) for f in FILES}}
    for c, k in (("matched", "pairs"), ("zero", "pairs"), ("matched", "none")):
        d, w = [], []
        for ln in (1, 2, 3, 4, 5):
            a, b = bench & (L == ln) & eq, bench & (L == ln) & ~eq
            if a.sum() >= 20 and b.sum() >= 20:
                d.append(rate(c, k, a)[0] - rate(c, k, b)[0]); w.append(int(a.sum()))
        diff = float(np.average(d, weights=w))
        out["output_equal_to_input"][f"all six files | {c} {k} | with minus without, equal length"] = diff
        print(f"   {c:7s} {k:5s}: with minus without, at equal program length: {100*diff:+.1f} points")

    # ---- 5. wrong fits on tasks with an unread input: do they read it?
    print("\n5. Fits on tasks with an unread input: does the returned program read an input the reference leaves alone?")
    out["fits_reading_the_unread_input"] = {}
    for c, k in (("matched", "pairs"), ("zero", "pairs")):
        cnt = collections.Counter()
        for i in np.where(bench & un)[0]:
            t = ts[i]
            ref = {a for _, args in t["prog"] for a in args if a < len(t["sig"])}
            for x in runs[(c, k)][i]:
                if x["prog"] is None or x["cands"] > BUDGET:
                    continue
                mine = {a for _, args in x["prog"] for a in args if a < len(t["sig"])}
                cnt[("right" if x["right"] else "wrong", bool(mine - ref))] += 1
        row = {f"{a} fits, reads it: {b}": cnt[(a, b)] for a in ("right", "wrong") for b in (False, True)}
        out["fits_reading_the_unread_input"][f"{c} {k}"] = row
        print(f"   {c:7s} {k:5s}: " + ", ".join(f"{a}: {b}" for a, b in row.items()))
    json.dump(out, open(f"{RES}/explore25_stored.json", "w"), indent=1)


if __name__ == "__main__":
    main()
