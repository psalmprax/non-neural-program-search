"""Blind search to completion in the loop language (no duplicate-state merging is sound there).
First 30 tasks of the seed-6 test set, 20 s limit per task."""
import paths  # results are read from and written to ../results
import json, time
import numpy as np
import reglang as R
test = R.make_dataset(300, 9000 + 60 + 3)[:30]
res = []
for t in test:
    t0, n, sol = time.time(), 0, None
    frontier = [()]
    for depth in range(1, R.MAXLEN + 1):
        nxt = []
        for prefix in frontier:
            if time.time() - t0 > 20.0:
                break
            for s in R.allowed(prefix):
                body = prefix + (s,)
                st = [R.run_body(body, x) for x in t["ins"]]
                n += 1
                if any(z is None for z in st) or any(z[0][:z[4]] != o[:z[4]] for z, o in zip(st, t["outs"])):
                    continue
                if s < R.G0 and all(z[0] == o for z, o in zip(st, t["outs"])):
                    sol = body
                    break
                nxt.append(body)
            if sol:
                break
        if sol or time.time() - t0 > 20.0:
            break
        frontier = nxt
    res.append({"solved": sol is not None, "secs": time.time() - t0, "execs": n, "ref_len": len(t["prog"])})
json.dump(res, open("results3_blindreg.json", "w"))
L = np.array([r["ref_len"] for r in res]); sol = np.array([r["solved"] for r in res])
print("loop language, blind to completion (20 s limit): solved", int(sol.sum()), "/ 30, total", round(sum(r["secs"] for r in res)), "s; by length",
      {int(l): f"{int(sol[L==l].sum())}/{int((L==l).sum())}" for l in sorted(set(L))})
lk = json.load(open("results3_reglook_6.json"))["results"]["trace/lookahead"]
fw = json.load(open("results3_reglang_6.json"))["results"]["trace/boosted_trees"]
print("same tasks: look-ahead solved", sum(c is not None for c in lk["cands"][:30]), "/ 30 in", round(sum(lk["secs"][:30])), "s; forward trace-guided solved",
      sum(c is not None for c in fw["cands"][:30]), "/ 30 (search time for all 300 tasks:", round(fw["search_s"]), "s)")
