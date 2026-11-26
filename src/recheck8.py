"""Independent re-check for the eighth study's loops (started from matching): regenerate each pool,
re-execute every reported solution, check curves. Usage: TN_MAXLEN=7 python3 recheck8.py"""
import paths  # results are read from and written to ../results
import json

from dsl import make_dataset, run, TOK, MAXLEN

n = 0
for s in (10, 11, 12, 13, 14):
    pool = make_dataset(1000, "idiom", 5000 + s)
    r = json.load(open(f"results7_loop_idiom_L{MAXLEN}_{s}_m0.json"))
    assert r["ref_len"] == [len(t["prog"]) for t in pool]
    for arm, v in r["arms"].items():
        assert v["curve"] == [sum(1 for x in v["solved_round"] if x is not None and x <= k) for k in range(6)]
        for t, p in zip(pool, v["progs"]):
            if p is not None:
                assert len(p) <= MAXLEN and [run([TOK[x] for x in p], a) for a in t["ins"]] == t["outs"]
                n += 1
print(f"loops started from matching: {n} reported solutions re-executed on regenerated pools, all correct; curves consistent")
