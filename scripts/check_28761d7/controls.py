"""Control for the "click" arms of commit 28761d7.

A click reads the true output of one held-out row, picked by the method.  In the commit's tables the other arms get the
three training examples only.  Here the study 31 engine gets the same clicked rows as extra examples ("same rows"), or the
same number of rows drawn at random ("random rows"); every arm is judged on the rows it was not given, by the commit's own
_eval_unqueried.  argv: <set: realistic|dates> <time limit> <out json>"""
# Part of the check of commit 28761d7 (docs/check_28761d7.md). It ran against that commit; later commits change some of the
# interfaces it calls. Outputs: results/check_28761d7/ (set NNPS_CHECK_OUT to write elsewhere).
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
REPO = _os.path.normpath(_os.path.join(_HERE, "..", ".."))
SRC = _os.path.join(REPO, "src")
WORK = _os.environ.get("NNPS_CHECK_OUT", _os.path.join(REPO, "results", "check_28761d7"))
import json, random, sys
sys.path.insert(0, SRC)
import bench_hybrid31 as B31, slm_hybrid as H
from nnps.strings import synthesize_strings

NAME, T, OUT = sys.argv[1], float(sys.argv[2]), sys.argv[3]

def legacy(ex):                                           # the study 31 engine, called as the commit's benchmark calls it
    return synthesize_strings(ex, time_limit=T, split=True, patience=2, use_views=True, full_column_views=False, top_k=1, unify=False)

def judge(r, te_in, te_out, excl):
    return bool(r is not None and B31._eval_unqueried(r, te_in, te_out, r["view_specs"], excl)[0])

rows = []
for ti, t in enumerate(B31.load_tasks(NAME)):
    tr_in, tr_out, te_in, te_out = t["train_in"], t["train_out"], t["test_in"], t["test_out"]
    ex = list(zip(tr_in, tr_out))
    row = {"name": t["name"], "split": t.get("split"), "n_test": len(te_out)}
    row["legacy"] = judge(legacy(ex), te_in, te_out, [])
    r_ast, _ = H.synthesize_with_ast_ranker(tr_in, tr_out, te_in, time_limit=T, top_k=8, use_views=True, full_column_views=True, split=True, patience=2)
    q = {1: [], 2: []}
    row["ranker"] = judge(r_ast, te_in, te_out, [])
    row["click1"] = row["click2"] = False
    if r_ast is not None:
        fits, specs = r_ast["fits_found"], r_ast["view_specs"]
        lab = {tuple(r): y for r, y in zip(te_in, te_out)}
        for k in (1, 2):
            f, ad = H.active_disambiguate(fits, tr_in, tr_out, te_in, lambda r, _o: lab[tuple(r)], view_specs=specs, max_clicks=k)
            q[k] = list(ad["queried_rows"])
            row[f"click{k}"] = bool(B31._eval_unqueried(f, te_in, te_out, specs, q[k])[0])
    rng = random.Random(7000 + ti)
    for k in (1, 2):
        row[f"clicks{k}"] = len(q[k])
        if not q[k]:                                      # no click was used: the control has no extra example either
            row[f"same{k}"] = row[f"random{k}"] = row["legacy"]
            continue
        row[f"same{k}"] = judge(legacy(ex + [(te_in[j], te_out[j]) for j in q[k]]), te_in, te_out, q[k])
        rq = rng.sample(range(len(te_in)), len(q[k]))
        row[f"random{k}"] = judge(legacy(ex + [(te_in[j], te_out[j]) for j in rq]), te_in, te_out, rq)
    rows.append(row)
    print(ti, row["name"], {k: row[k] for k in ("legacy", "ranker", "click1", "same1", "random1", "click2", "same2", "random2")}, flush=True)
json.dump({"set": NAME, "t": T, "rows": rows}, open(OUT, "w"), indent=1)
n = len(rows)
print("SUMMARY", NAME, n, "tasks:", {k: round(100 * sum(r[k] for r in rows) / n, 1) for k in ("legacy", "ranker", "click1", "same1", "random1", "click2", "same2", "random2")},
      "mean clicks", round(sum(r["clicks1"] for r in rows) / n, 2), round(sum(r["clicks2"] for r in rows) / n, 2))
