"""PROSE, 327 tasks with held-out examples: the arms of validate_prose31.py next to study 31's registered engine and
language model. Exploratory: PROSE was study 31's test set.

    python3 src/validate_prose31.py --dataset prose --only-heldout --controls      # results/validate_prose31_prose.json
    python3 src/analyze_hybrid31.py                                                 # results/analysis_hybrid31_prose.{json,txt}

Paired bootstrap over tasks (10,000 resamples) and exact McNemar tests, as in analyze_study31.py. No PROSE text is
read or written here: task names, feature labels and scores only.
"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from explore31 import answer_at  # noqa: E402

RES = os.path.join(HERE, "..", "results")
STRING_ONLY = {"Substring", "Concatenation", "Casing", "Conditional", "Multicolumn"}
BUDGET = 10.0


def boot(d, seed):
    rng = np.random.default_rng(seed)
    bs = d[rng.integers(0, len(d), (10000, len(d)))].mean(1) * 100
    return round(100 * float(d.mean()), 1), round(float(np.percentile(bs, 2.5)), 1), round(float(np.percentile(bs, 97.5)), 1)


def mcnemar(a, b):
    n10, n01 = int(((a == 1) & (b == 0)).sum()), int(((a == 0) & (b == 1)).sum())
    m = n10 + n01
    p = 1.0 if m == 0 else min(1.0, 2 * sum(math.comb(m, i) for i in range(min(n10, n01) + 1)) / 2 ** m)
    return n10, n01, p


def main(path=None):
    new = json.load(open(path or os.path.join(RES, "validate_prose31_prose.json")))
    rows = [r for r in new["rows"] if not r.get("skipped") and r.get("test", 0) > 0]
    load = lambda f: {r["name"]: r for r in json.load(open(os.path.join(RES, "study31", f)))["rows"]}
    etl, plain, llm = load("etl_prose.json"), load("plain_prose.json"), load("llm_prose.json")
    n = len(rows)
    A = lambda f: np.array([float(bool(f(r))) for r in rows])
    at = lambda table, r: answer_at(table[r["name"]], BUDGET) or {}
    etl_right, etl_fits = A(lambda r: at(etl, r).get("right")), A(lambda r: at(etl, r))
    plain_right, plain_fits = A(lambda r: at(plain, r).get("right")), A(lambda r: at(plain, r))
    llm_right = A(lambda r: llm[r["name"]]["right"])
    arm = lambda a, k="right": A(lambda r: r["arms"].get(a, {}).get(k))
    pc = lambda x: round(100 * float(np.mean(x)), 1)
    lines = []

    def say(s=""):
        lines.append(s)
        print(s)

    out = {"tasks": n, "config": new["config"], "levels": {}}
    say(f"PROSE, {n} tasks with held-out examples; settings {new['config']}")
    say()
    say(f"{'':44s} fits   right")
    for name, f, r in (("plain search (study 31, registered)", plain_fits, plain_right), ("study 31's engine (registered)", etl_fits, etl_right)):
        out["levels"][name] = {"fits": pc(f), "right": pc(r)}
        say(f"{name:44s} {pc(f):5.1f}  {pc(r):5.1f}")
    for a, label in (("lightest_topk", "the lightest of the k fits"), ("ast_ranker", "the hand-set ranker over the k fits"),
                     ("oracle_topk", "the best possible choice among the k fits")):
        out["levels"][label] = {"fits": pc(arm(a, "fits")), "right": pc(arm(a))}
        say(f"{label:44s} {pc(arm(a, 'fits')):5.1f}  {pc(arm(a)):5.1f}")
    out["levels"]["language model (study 31)"] = {"right": pc(llm_right)}
    say(f"{'language model (study 31)':44s}        {pc(llm_right):5.1f}")
    say()
    out["tests"] = {}
    for label, x, y, seed in (("lightest of k - study 31's engine", arm("lightest_topk"), etl_right, 1),
                              ("ranker - study 31's engine", arm("ast_ranker"), etl_right, 2),
                              ("ranker - lightest of k", arm("ast_ranker"), arm("lightest_topk"), 3),
                              ("best possible choice - study 31's engine", arm("oracle_topk"), etl_right, 4),
                              ("lightest of k - language model", arm("lightest_topk"), llm_right, 5),
                              ("best possible choice - language model", arm("oracle_topk"), llm_right, 6)):
        d, lo, hi = boot(x - y, seed)
        a10, a01, p = mcnemar(x, y)
        out["tests"][label] = {"points": d, "ci95": [lo, hi], "only first": a10, "only second": a01, "mcnemar p": float(f"{p:.3g}")}
        say(f"{label:44s} {d:+6.1f} ({lo:+.1f} to {hi:+.1f}); only first {a10}, only second {a01}, p = {p:.3g}")
    x, y = arm("lightest_topk"), llm_right
    out["overlap, lightest of k and language model"] = {"both": int((x * y).sum()), "only engine": int((x * (1 - y)).sum()),
                                                        "only model": int(((1 - x) * y).sum()), "neither": int(((1 - x) * (1 - y)).sum())}
    say(f"lightest of k and language model: {out['overlap, lightest of k and language model']}")
    say()
    text = np.array([set(r.get("features") or []) <= STRING_ONLY for r in rows])
    out["subsets"] = {}
    for label, m in (("text only", text), ("date, time or number", ~text)):
        out["subsets"][label] = {"n": int(m.sum()), "study 31's engine": pc(etl_right[m]), "lightest of k": pc(arm("lightest_topk")[m]),
                                 "ranker": pc(arm("ast_ranker")[m]), "best possible choice": pc(arm("oracle_topk")[m]), "language model": pc(llm_right[m])}
        say(f"{label}: {out['subsets'][label]}")
    cpu = np.array([r.get("search_cpu", 0.0) for r in rows])
    ecpu = np.array([etl[r["name"]]["cpu_end"] for r in rows])
    out["search cpu"] = {"k fits: total hours": round(float(cpu.sum()) / 3600, 2), "k fits: median s": round(float(np.median(cpu)), 2),
                         "k fits: tasks at the limit": int((cpu >= BUDGET - 0.01).sum()),
                         "study 31's engine: total hours": round(float(ecpu.sum()) / 3600, 2), "study 31's engine: median s": round(float(np.median(ecpu)), 3)}
    say(f"search cpu: {out['search cpu']}")
    say(f"fits a task: mean {np.mean([r.get('n_fits', 0) for r in rows]):.2f}; tasks whose fits disagree on a held-out row: "
        f"{sum(r.get('unique_behaviors', 0) >= 2 for r in rows)}")
    say()
    # clicks, judged on the rows not asked about, against study 31's engine given the same rows as extra examples
    out["clicks"] = {}
    for k in (1, 2):
        a, key = f"active_{k}c", f"same_rows_{k}c"
        clicks = np.array([r["arms"].get(a, {}).get("clicks", 0) for r in rows])
        pairs, lm = [], []
        for i, r in enumerate(rows):
            d = r["arms"].get(a, {})
            click = 0.0 if not d.get("fits") else d.get("right_unqueried")      # no fit: no click, wrong on every row
            c = (r.get("controls") or {}).get(key)
            ctl = c.get("right_unqueried") if c is not None else etl_right[i]   # no click: the registered run stands
            if click is not None and ctl is not None:
                pairs.append((float(bool(click)), float(bool(ctl))))
                lm.append(llm_right[i])
        xa, xb = np.array([p[0] for p in pairs]), np.array([p[1] for p in pairs])
        d, lo, hi = boot(xa - xb, 10 + k)
        a10, a01, p = mcnemar(xa, xb)
        out["clicks"][f"up to {k}"] = {"tasks with a click": int((clicks > 0).sum()), "mean clicks": round(float(clicks.mean()), 2),
                                       "right on all rows": pc(arm(a)), "n comparable": len(pairs), "click arm": pc(xa),
                                       "study 31's engine + same rows": pc(xb), "points": d, "ci95": [lo, hi], "only click": a10,
                                       "only same rows": a01, "mcnemar p": float(f"{p:.3g}"), "language model, same tasks": pc(lm)}
        say(f"up to {k} click(s): used on {int((clicks > 0).sum())} tasks (mean {clicks.mean():.2f}); on the rows not asked about, "
            f"{len(pairs)} tasks: click arm {pc(xa)}, study 31's engine with the same rows {pc(xb)}: {d:+.1f} ({lo:+.1f} to {hi:+.1f}), "
            f"only click {a10}, only same rows {a01}, p = {p:.3g}; language model on these tasks {pc(lm)}")
    json.dump(out, open(os.path.join(RES, "analysis_hybrid31_prose.json"), "w"), indent=1)
    open(os.path.join(RES, "analysis_hybrid31_prose.txt"), "w").write("\n".join(lines) + "\n")
    return out


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
