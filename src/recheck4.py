"""Independent re-check for the fourth study: regenerate the test tasks from their seeds and re-execute
every reported solution from the stored JSON, without importing the search or the feature code.
Usage: [TN_MAXLEN=<5|7>] python3 recheck4.py list     |     python3 recheck4.py loop"""
import paths  # results are read from and written to ../results
import json, sys

lang = sys.argv[1]
res, n = {}, 0
for seed in (6, 7, 8):
    if lang == "list":
        from dsl import make_dataset, run, TOK, MAXLEN
        test = make_dataset(300, "uniform", 2000 + 10 * seed + 3)
        f = f"results4_list_L{MAXLEN}_{seed}.json"
        check = lambda t, p: len(p) <= MAXLEN and [run([TOK[x] for x in p], a) for a in t["ins"]] == t["outs"]
    else:
        import reglang as R
        test = R.make_dataset(300, 9000 + 10 * seed + 3)
        f = f"results4_loop_{seed}.json"
        ix = {name: i for i, name in enumerate(R.NAMES)}
        check = lambda t, p: (len(p) <= R.MAXLEN and R.grammatical([ix[x] for x in p])
                              and [R.run_body([ix[x] for x in p], a)[0] for a in t["ins"]] == t["outs"])
    r = json.load(open(f))
    assert r["ref_len"] == [len(t["prog"]) for t in test], f
    for k, v in r["results"].items():
        assert len(v["cands"]) == len(v["progs"]) == 300
        for t, c, p in zip(test, v["cands"], v["progs"]):
            assert (c is None) == (p is None)
            if p is not None:
                assert 1 <= c <= 1000 and check(t, p), (f, k)
                n += 1
        res.setdefault(k, []).append(sum(1 for c in v["cands"] if c is not None))
print(f"{lang}: solved within 1,000 candidates per seed:", res)
print(f"{lang}: {n} reported solutions re-executed on regenerated tasks, all correct")
