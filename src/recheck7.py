"""Independent re-check for the seventh study: regenerate each pool, re-execute every reported solution,
check curves. Usage: TN_MAXLEN=<5|7> python3 recheck7.py <regime>"""
import paths  # results are read from and written to ../results
import json, os, sys

from dsl import make_dataset, run, TOK, MAXLEN

regime, n, files = sys.argv[1], 0, 0
for seed in (10, 11, 12, 13, 14):
    f = f"results7_loop_{regime}_L{MAXLEN}_{seed}.json"
    if not os.path.exists(f):
        continue
    pool = make_dataset(1000, regime, {"idiom": 5000, "uniform": 6000}[regime] + seed)
    r = json.load(open(f))
    assert r["ref_len"] == [len(t["prog"]) for t in pool], f
    files += 1
    c0 = {a["curve"][0] for k, a in r["arms"].items()}
    assert len(c0) == 1, "round 0 must be the same blind search in every arm"
    for arm, v in r["arms"].items():
        for t, sr, p in zip(pool, v["solved_round"], v["progs"]):
            assert (sr is None) == (p is None)
            if p is not None:
                prog = [TOK[x] for x in p]
                assert len(prog) <= MAXLEN and [run(prog, a) for a in t["ins"]] == t["outs"], (f, arm)
                n += 1
        assert v["curve"] == [sum(1 for x in v["solved_round"] if x is not None and x <= k) for k in range(6)], (f, arm)
print(f"{regime} L{MAXLEN}: {files} pools, {n} reported solutions re-executed on regenerated pools, all correct; curves consistent")
