"""Study 31: analysis. python3 analyze_study31.py -> results/analysis31.json and a text summary.

Arms: plain (study 30's search), etl (splitting the output, date/time/number views, patience 2), llm (a language
model answering the held-out inputs directly; if its results exist), on PROSE's Transformation.Text tasks.
Task right: every held-out example right. Paired bootstrap over tasks (10,000 resamples), Holm over the primary
tests, exact McNemar beside each.
"""
import json
import math
import os

import numpy as np

from explore31 import answer_at
import prose31

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "results")
S31 = os.path.join(RES, "study31")
REG = json.load(open(os.path.join(HERE, "..", "docs", "prereg_study31.json")))
BUDGETS = [0.1, 0.3, 1.0, 3.0, 10.0]
STRING_ONLY = {"Substring", "Concatenation", "Casing", "Conditional", "Multicolumn"}


def boot(d, seed, n=10000):
    rng = np.random.default_rng(seed)
    bs = d[rng.integers(0, len(d), (n, len(d)))].mean(1)
    p = min(1.0, 2 * min((np.sum(bs <= 0) + 1) / (n + 1), (np.sum(bs >= 0) + 1) / (n + 1))) if d.any() else 1.0
    return round(100 * float(d.mean()), 1), [round(100 * float(np.percentile(bs, 2.5)), 1), round(100 * float(np.percentile(bs, 97.5)), 1)], float(p)


def mcnemar(a, b):
    n01 = int(np.sum((a == 0) & (b == 1))); n10 = int(np.sum((a == 1) & (b == 0))); n = n01 + n10
    if n == 0:
        return [n01, n10, 1.0]
    return [n01, n10, round(min(1.0, 2 * sum(math.comb(n, i) for i in range(min(n01, n10) + 1)) / 2 ** n), 4)]


def holm(ps, alpha=0.05):
    order = sorted(range(len(ps)), key=lambda i: ps[i]); ok, out = True, [False] * len(ps)
    for r, i in enumerate(order):
        ok = ok and ps[i] <= alpha / (len(ps) - r); out[i] = ok
    return out


def main():
    tasks = {t["name"]: t for t in prose31.load()}
    arms = {}
    for arm in ("plain", "etl"):
        f = os.path.join(S31, f"{arm}_prose.json")
        if os.path.exists(f):
            arms[arm] = {r["name"]: r for r in json.load(open(f))["rows"]}
    llm_f = os.path.join(S31, "llm_prose.json")
    llm = {r["name"]: r for r in json.load(open(llm_f))["rows"]} if os.path.exists(llm_f) else None
    names = [n for n in tasks if tasks[n]["test_out"]]
    subsets = {"all": names, "string only": [n for n in names if set(tasks[n]["features"]) <= STRING_ONLY],
               "date, time or number": [n for n in names if not set(tasks[n]["features"]) <= STRING_ONLY]}

    def right(arm, n, b=10.0):
        if arm == "llm":                                 # scored on the runner (amendment 1), or an answer list
            row = llm.get(n) or {}
            if "right" in row:
                return float(bool(row["right"]))
            a = row.get("answer")
            return float(a is not None and a == tasks[n]["test_out"])
        a = answer_at(arms[arm][n], b) if n in arms[arm] else None
        return float(bool(a and a.get("right")))

    def share(arm, n, b=10.0):
        if arm == "llm":
            row = llm.get(n) or {}
            if "share" in row:
                return float(row["share"])
            a = row.get("answer")
            return 0.0 if a is None else sum(x == y for x, y in zip(a, tasks[n]["test_out"])) / len(tasks[n]["test_out"])
        a = answer_at(arms[arm][n], b) if n in arms[arm] else None
        return float((a or {}).get("share") or 0.0)

    def solved(arm, n, b=10.0):
        return float(bool(answer_at(arms[arm][n], b))) if n in arms[arm] else 0.0
    out = {"tasks": len(tasks), "with held-out examples": len(names), "subsets": {k: len(v) for k, v in subsets.items()}, "levels": {}, "tests": {}}
    lines = []
    for sub, nn in subsets.items():
        lv = {}
        for arm in list(arms) + (["llm"] if llm else []):
            if arm == "llm":
                lv[arm] = {"right": round(100 * np.mean([right(arm, n) for n in nn]), 1), "examples right": round(100 * np.mean([share(arm, n) for n in nn]), 1)}
            else:
                lv[arm] = {f"right {b:g} s": round(100 * np.mean([right(arm, n, b) for n in nn]), 1) for b in BUDGETS}
                lv[arm].update({f"solved {b:g} s": round(100 * np.mean([solved(arm, n, b) for n in nn]), 1) for b in BUDGETS})
                lv[arm]["examples right 10 s"] = round(100 * np.mean([share(arm, n) for n in nn]), 1)
            lines.append(f"{sub:22s} {arm:6s} " + json.dumps(lv[arm]))
        out["levels"][sub] = lv
    res = {}
    for k, t in enumerate(REG["tests"]):
        arm_a, arm_b, sub, what, b = t["a"], t["b"], t["subset"], t["what"], t.get("budget", 10.0)
        if arm_a not in arms and arm_a != "llm" or arm_b not in arms and arm_b != "llm" or ("llm" in (arm_a, arm_b) and not llm):
            res[t["id"]] = {"test": t, "verdict": "not run (an arm has no results)"}
            continue
        f = {"right": right, "solved": solved, "examples right": share}[what]
        nn = subsets[sub]
        xa = np.array([f(arm_a, n, b) if arm_a != "llm" else f(arm_a, n) for n in nn])
        xb = np.array([f(arm_b, n, b) if arm_b != "llm" else f(arm_b, n) for n in nn])
        d, ci, p = boot(xa - xb, 31000 + k)
        res[t["id"]] = {"test": t, "tasks": len(nn), f"{arm_a} - {arm_b} (points)": d, "95% interval": ci, "p": round(p, 4),
                        "McNemar (only a, only b, p)": mcnemar(xb, xa) if what != "examples right" else None,
                        "by interval": f"{arm_a} ahead" if ci[0] > 0 else (f"{arm_b} ahead" if ci[1] < 0 else "inconclusive")}
    prim = [i for i in res if res[i]["test"].get("primary") and "p" in res[i]]
    for i, ok in zip(prim, holm([res[i]["p"] for i in prim])):
        t = res[i]["test"]
        res[i]["after Holm"] = ((f"{t['a']} ahead" if res[i][f"{t['a']} - {t['b']} (points)"] > 0 else f"{t['b']} ahead") if ok else "inconclusive")
    for i, r in res.items():
        if "p" in r:
            r["verdict"] = r.get("after Holm", r["by interval"])
            r["as forecast"] = r["verdict"] == r["test"]["forecast"]
            lines.append(f"{i} {'P' if r['test'].get('primary') else ' '} {r['test']['a']}-{r['test']['b']} {r['test']['what']} {r['test']['subset']}: "
                         f"{r[f'{r['test']['a']} - {r['test']['b']} (points)']:+.1f} {r['95% interval']} p={r['p']} -> {r['verdict']} (forecast {r['test']['forecast']})")
        else:
            lines.append(f"{i}: {r['verdict']}")
    out["tests"] = res
    json.dump(out, open(os.path.join(RES, "analysis31.json"), "w"), indent=1)
    print("\n".join(lines))


if __name__ == "__main__":
    main()
