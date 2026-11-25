import paths  # results are read from and written to ../results
import json, sys
from dsl import make_dataset, run, TOK, MAXLEN
res, n = {}, 0
for seed in (6, 7, 8):
    test = make_dataset(300, "uniform", 2000 + 10 * seed + 3)
    files = [f"results3_list_L{MAXLEN}_{seed}.json", f"results3_raw_list_{seed}{'_L7' if MAXLEN == 7 else ''}.json"]
    for f in files:
        r = json.load(open(f))
        assert r["ref_len"] == [len(t["prog"]) for t in test], f
        for k, v in r["results"].items():
            for t, c, p in zip(test, v["cands"], v["progs"]):
                assert (c is None) == (p is None)
                if p is not None:
                    prog = [TOK[x] if isinstance(x, str) else x for x in p]
                    assert len(prog) <= MAXLEN and [run(prog, a) for a in t["ins"]] == t["outs"]
                    n += 1
            res.setdefault(k, []).extend(v["cands"])
    b = json.load(open(f"results3_blind_L{MAXLEN}_{seed}.json"))
    res.setdefault("blind", []).extend(b["cands"])
print(f"list language, {MAXLEN} steps, solved<=1000 of 900:", {k: sum(1 for c in v if c is not None and c <= 1000) for k, v in res.items() if len(v) == 900})
print("   one-seed keys:", {k: f"{sum(1 for c in v if c is not None and c <= 1000)}/{len(v)}" for k, v in res.items() if len(v) != 900}, "| solutions re-executed:", n)
