"""Study 30: analysis. python3 analyze_study30.py [dev]

Per task set (BUSTLE's 38 tasks, SyGuS's 89; or the synthetic development set): share of tasks solved (a program
that fits every training example within the budget) and right (solved, and giving the expected output on every
test example), for the plain search (one run: its order is fixed) and the scorer (mean over three runs, one per
training seed). Paired bootstrap over tasks, 10,000 resamples, 95% interval and two-sided p; the four primary tests
by Holm's correction; an exact McNemar test (scorer run 1 against plain) beside each primary test.
"""
import glob
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "results")
DEV = len(sys.argv) > 1 and sys.argv[1] == "dev"
REGF = os.path.join(HERE, "..", "docs", "prereg_study30.json")
REG = json.load(open(REGF)) if os.path.exists(REGF) else None
BUDGETS = [0.1, 0.31, 1.0, 3.0, 10.0, 30.0]


def rows(set_, arm, sub=""):
    out = {}
    for f in sorted(glob.glob(f"{RES}/results30_{set_}_{arm}{'_' + sub if sub else ''}_[0-9].json")):
        r = json.load(open(f))
        for x in r["rows"]:
            out.setdefault(x["name"], []).append(x)
    return out


def hit(x, b, what):
    if x.get("skipped") or not x.get("found") or x["cpu"] is None or x["cpu"] > b:
        return False
    return bool(x["right"]) if what == "right" else True


def per_task(R, names, b, what):
    return np.array([np.mean([hit(x, b, what) for x in R[n]]) for n in names])


def boot(d, seed, n=10000):
    rng = np.random.default_rng(seed)
    bs = d[rng.integers(0, len(d), (n, len(d)))].mean(1)
    p = min(1.0, 2 * min((np.sum(bs <= 0) + 1) / (n + 1), (np.sum(bs >= 0) + 1) / (n + 1))) if d.any() else 1.0
    return [round(100 * float(d.mean()), 1), round(100 * float(np.percentile(bs, 2.5)), 1), round(100 * float(np.percentile(bs, 97.5)), 1)], float(p)


def mcnemar(a, b):
    """exact two-sided McNemar test on paired 0/1 outcomes"""
    n01 = int(np.sum((a == 0) & (b == 1))); n10 = int(np.sum((a == 1) & (b == 0)))
    n = n01 + n10
    if n == 0:
        return n01, n10, 1.0
    k = min(n01, n10)
    p = min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)
    return n01, n10, round(p, 4)


def holm(ps, alpha=0.05):
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    ok, out = True, [False] * len(ps)
    for r, i in enumerate(order):
        ok = ok and ps[i] <= alpha / (len(ps) - r)
        out[i] = ok
    return out


def main():
    sets = ["dev"] if DEV else ["bustle", "sygus"]
    sub_p, sub_s = ("a", "a_z-3") if DEV else ("", "")
    out = {"sets": {}, "tests": {}}
    lines = []
    data = {}
    for s in sets:
        P, S = rows(s, "plain", sub_p), rows(s, "scored", sub_s)
        names = [n for n in P if n in S and not P[n][0].get("skipped")]
        names_r = [n for n in names if P[n][0].get("tests", 1) > 0]          # right needs held-out examples
        skipped = [n for n in P if P[n][0].get("skipped")]
        data[s] = (P, S, names, names_r)
        cell = {"tasks": len(names), "tasks with held-out examples": len(names_r),
                "C/Python mismatches": sum(1 for R in (P, S) for n in names for x in R[n] if x.get("mismatch")),
                "searches stopped by the value cap": sum(1 for R in (P, S) for n in names for x in R[n] if x.get("value_cap_hit")), "skipped": {n: P[n][0]["skipped"] for n in skipped}, "scored runs per task": len(S[names[0]]) if names else 0}
        for what in ("solved", "right"):
            nn = names if what == "solved" else names_r
            for arm, R in (("plain", P), ("scored", S)):
                cell[f"{arm} {what}"] = {f"{b:g} s": round(100 * float(per_task(R, nn, b, what).mean()), 1) if nn else None for b in BUDGETS}
            for arm in ("plain", "scored"):
                lines.append(f"{s:7s} {what:6s} {arm:6s} " + " ".join(f"{b:g}s {cell[f'{arm} {what}'][f'{b:g} s']}" for b in BUDGETS))
        fits = [x for n in names_r for x in S[n] if x.get("found")]
        pf = [x for n in names_r for x in P[n] if x.get("found")]
        cell["right among fits (scored, plain)"] = [round(float(np.mean([bool(x["right"]) for x in fits])), 3) if fits else None,
                                                    round(float(np.mean([bool(x["right"]) for x in pf])), 3) if pf else None]
        cell["values stored per CPU second (plain, scored)"] = [round(float(np.mean([x["values"] / max(x["cpu_end"], 1e-3) for n in names for x in R[n]])))
                                                                for R in (P, S)]
        out["sets"][s] = cell
    tests = REG["tests"] if REG else [{"id": f"D{i}", "set": "dev", "budget": b, "what": "right", "primary": True} for i, b in enumerate((1.0, 10.0))]
    res = {}
    for n_, t in enumerate(tests):
        if t["set"] not in data:
            continue
        P, S, names, names_r = data[t["set"]]
        names = names if t["what"] == "solved" else names_r
        if len(names) < 10:                            # registered: a test on fewer than 10 tasks is not run
            res[t["id"]] = {"test": t, "tasks": len(names), "verdict": "not run (fewer than 10 tasks)"}; continue
        a, b = per_task(S, names, t["budget"], t["what"]), per_task(P, names, t["budget"], t["what"])
        ci, p = boot(a - b, 30000 + n_)
        first = np.array([float(hit(S[n][0], t["budget"], t["what"])) for n in names])
        res[t["id"]] = {"test": t, "tasks": len(names), "difference (points)": ci[0], "95% interval": ci[1:], "p": round(p, 4),
                        "McNemar (scored run 1 against plain): scored only, plain only, p": mcnemar(b, first),
                        "by interval": "scored ahead" if ci[1] > 0 else ("plain ahead" if ci[2] < 0 else "inconclusive")}
    ids = [t["id"] for t in tests if t.get("primary") and t["id"] in res and "p" in res[t["id"]]]
    for i, ok in zip(ids, holm([res[i]["p"] for i in ids])):
        res[i]["after Holm"] = ("scored ahead" if res[i]["difference (points)"] > 0 else "plain ahead") if ok else "inconclusive"
    for i, r in res.items():
        if "p" not in r:
            lines.append(f"{i:4s} {r['test']['set']} {r['test']['what']}: {r['verdict']}"); continue
        r["verdict"] = r.get("after Holm", r["by interval"])
        r["as forecast"] = r["verdict"] == r["test"].get("forecast")
        t = r["test"]
        lines.append(f"{i:4s} {'P' if t.get('primary') else ' '} {t['set']} {t['what']} @{t['budget']:g}s: scored - plain {r['difference (points)']:+.1f} "
                     f"[{r['95% interval'][0]:+.1f}, {r['95% interval'][1]:+.1f}] p={r['p']:.4f} McNemar {r['McNemar (scored run 1 against plain): scored only, plain only, p']} -> {r['verdict']}"
                     f"{'' if DEV else ' (forecast: ' + str(t.get('forecast')) + ')'}")
    out["tests"] = res
    json.dump(out, open(f"{RES}/analysis30_{'dev' if DEV else 'test'}.json", "w"), indent=1)
    print("\n".join(lines))


if __name__ == "__main__":
    main()
