"""PROSE, 327 tasks with held-out examples: the commit's arms next to study 31's registered engine and language model."""
# Part of the check of commit 28761d7 (docs/check_28761d7.md). It ran against that commit; later commits change some of the
# interfaces it calls. Outputs: results/check_28761d7/ (set NNPS_CHECK_OUT to write elsewhere).
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
REPO = _os.path.normpath(_os.path.join(_HERE, "..", ".."))
SRC = _os.path.join(REPO, "src")
WORK = _os.environ.get("NNPS_CHECK_OUT", _os.path.join(REPO, "results", "check_28761d7"))
import json, math, sys
import numpy as np
sys.path.insert(0, SRC)
from explore31 import answer_at
R = REPO + "/results/study31/"
W = WORK + "/"
STRING_ONLY = {"Substring", "Concatenation", "Casing", "Conditional", "Multicolumn"}
new = json.load(open(W + "validate_prose31_prose.json"))
rows = [r for r in new["rows"] if not r.get("skipped") and r.get("test", 0) > 0]
etl = {r["name"]: r for r in json.load(open(R + "etl_prose.json"))["rows"]}
llm = {r["name"]: r for r in json.load(open(R + "llm_prose.json"))["rows"]}
try:
    ctl = json.load(open(W + "prose_controls.json"))
except FileNotFoundError:
    ctl = {}
n = len(rows)
names = [r["name"] for r in rows]
A = lambda f: np.array([float(bool(f(r))) for r in rows])
etl_right = A(lambda r: (answer_at(etl[r["name"]], 10.0) or {}).get("right"))
etl_fits = A(lambda r: answer_at(etl[r["name"]], 10.0))
llm_right = A(lambda r: llm[r["name"]]["right"])
arm = lambda a, k="right": A(lambda r: r["arms"].get(a, {}).get(k))

def boot(d, seed):
    rng = np.random.default_rng(seed); bs = d[rng.integers(0, len(d), (10000, len(d)))].mean(1) * 100
    return round(100 * d.mean(), 1), round(float(np.percentile(bs, 2.5)), 1), round(float(np.percentile(bs, 97.5)), 1)
def mcn(a, b):
    n10 = int(((a == 1) & (b == 0)).sum()); n01 = int(((a == 0) & (b == 1)).sum()); m = n10 + n01
    p = 1.0 if m == 0 else min(1.0, 2 * sum(math.comb(m, i) for i in range(min(n10, n01) + 1)) / 2 ** m)
    return n10, n01, p
pc = lambda x: round(100 * float(np.mean(x)), 1)
out = {"tasks": n, "config": new["config"]}
print(f"{n} tasks | config {new['config']}")
print(f"registered (study 31): engine fits {pc(etl_fits)}  right {pc(etl_right)} | language model right {pc(llm_right)}")
lev = {}
for a in ("lightest_topk", "ast_ranker", "oracle_topk", "active_1c", "active_2c"):
    lev[a] = {"fits": pc(arm(a, "fits")), "right": pc(arm(a))}
    print(f"  {a:14s} fits {lev[a]['fits']:5.1f}  right on all held-out rows {lev[a]['right']:5.1f}")
out["levels"] = lev
tests = {}
for label, x, y, seed in (("lightest_topk - registered engine", arm("lightest_topk"), etl_right, 1),
                          ("ast_ranker - registered engine", arm("ast_ranker"), etl_right, 2),
                          ("ast_ranker - lightest_topk", arm("ast_ranker"), arm("lightest_topk"), 3),
                          ("oracle_topk - registered engine", arm("oracle_topk"), etl_right, 4),
                          ("ast_ranker - language model", arm("ast_ranker"), llm_right, 5),
                          ("oracle_topk - language model", arm("oracle_topk"), llm_right, 6)):
    d, lo, hi = boot(x - y, seed); a10, a01, p = mcn(x, y)
    tests[label] = {"diff": d, "ci": [lo, hi], "only first": a10, "only second": a01, "mcnemar p": round(p, 4)}
    print(f"  {label:36s} {d:+6.1f} ({lo:+.1f} to {hi:+.1f})  only first {a10}, only second {a01}, p = {p:.4g}")
out["tests"] = tests
x, y = arm("ast_ranker"), llm_right
out["overlap ranker / language model"] = {"both": int((x * y).sum()), "only ranker": int((x * (1 - y)).sum()), "only model": int(((1 - x) * y).sum()), "neither": int(((1 - x) * (1 - y)).sum())}
print("  overlap ranker / model:", out["overlap ranker / language model"])
sub = {"text only": [set(r.get("features") or []) <= STRING_ONLY for r in rows]}
sub["date, time or number"] = [not b for b in sub["text only"]]
out["subsets"] = {}
for s, m in sub.items():
    m = np.array(m)
    out["subsets"][s] = {"n": int(m.sum()), "registered engine": pc(etl_right[m]), "lightest_topk": pc(arm("lightest_topk")[m]), "ast_ranker": pc(arm("ast_ranker")[m]),
                         "oracle_topk": pc(arm("oracle_topk")[m]), "language model": pc(llm_right[m])}
    print(f"  {s}: {out['subsets'][s]}")
cpu = np.array([r.get("search_cpu", 0.0) for r in rows])
out["search cpu"] = {"total hours": round(float(cpu.sum()) / 3600, 2), "median s": round(float(np.median(cpu)), 2), "at the 10 s limit": int((cpu >= 9.99).sum())}
print("  search cpu:", out["search cpu"], "| registered engine: median", round(float(np.median([etl[x]["cpu_end"] for x in names])), 3), "s, total", round(sum(etl[x]["cpu_end"] for x in names) / 3600, 2), "h")
print("  fits in the pool: mean", round(float(np.mean([r.get("n_fits", 0) for r in rows])), 2), "| distinct behaviours: mean", round(float(np.mean([r.get("unique_behaviors", 0) for r in rows])), 2),
      "| tasks with 2 or more behaviours:", sum(r.get("unique_behaviors", 0) >= 2 for r in rows))
# ---- clicks: judged on the rows that were not asked about
for k in (1, 2):
    a = f"active_{k}c"
    clicks = np.array([r["arms"].get(a, {}).get("clicks", 0) for r in rows])
    def unq(r):
        d = r["arms"].get(a, {})
        if not d.get("fits"): return 0.0                      # no fit: no click, wrong on every row
        return None if d.get("right_unqueried") is None else float(bool(d["right_unqueried"]))
    cu = [unq(r) for r in rows]
    print(f"  clicks, up to {k}: used on {int((clicks > 0).sum())} tasks, mean {clicks.mean():.2f} | right on all rows {pc(arm(a))} | right on the rows not asked about {pc([c for c in cu if c is not None])} (of {sum(c is not None for c in cu)})")
    out[f"clicks up to {k}"] = {"tasks with a click": int((clicks > 0).sum()), "mean clicks": round(float(clicks.mean()), 2), "right, all rows": pc(arm(a)),
                                "right, rows not asked about": pc([c for c in cu if c is not None]), "n": sum(c is not None for c in cu)}
    for carm in (f"same{k}", f"random{k}"):
        if not any(carm in v for v in ctl.values()):
            continue
        cc = []
        for r, c in zip(rows, cu):
            v = ctl.get(r["name"], {}).get(carm, "missing")
            if v == "missing" or v == "shared key": cc.append(None)
            elif v is None: cc.append(float(etl_right[names.index(r["name"])]))        # no click: the registered run
            else: cc.append(None if v["right_unqueried"] is None else float(bool(v["right_unqueried"])))
        both = [(c, d) for c, d in zip(cu, cc) if c is not None and d is not None]
        if not both: continue
        xa, xb = np.array([b[0] for b in both]), np.array([b[1] for b in both])
        d, lo, hi = boot(xa - xb, 10 + k); a10, a01, p = mcn(xa, xb)
        lm = np.array([llm_right[i] for i, (c, d2) in enumerate(zip(cu, cc)) if c is not None and d2 is not None])
        print(f"    control {carm}: click arm {pc(xa)} | registered engine given the same number of extra rows {pc(xb)} | n {len(both)} | diff {d:+.1f} ({lo:+.1f} to {hi:+.1f}), only click {a10}, only control {a01}, p = {p:.4g} | language model on these tasks {pc(lm)}")
        out[f"clicks up to {k}"][carm] = {"n": len(both), "click arm": pc(xa), "control": pc(xb), "diff": d, "ci": [lo, hi], "only click": a10, "only control": a01, "mcnemar p": round(p, 4), "language model": pc(lm)}
json.dump(out, open(W + "prose_analysis.json", "w"), indent=1)
