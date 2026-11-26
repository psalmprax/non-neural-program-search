"""Independent re-check for the sixth study: regenerate the test tasks from their seeds and re-execute
every reported solution from the stored JSON, without the search or learner code."""
import paths  # results are read from and written to ../results
import json, os, random

import manyops as M

n, files = 0, 0
for K, cold in ((24, False), (100, False), (200, False), (200, True)):
    lang = M.Lang(K)
    for seed in (3, 4, 5):
        f = f"results6_K{K}_{seed}{'_cold' if cold else ''}.json"
        if not os.path.exists(f):
            continue
        base = 100000 + 1000 * seed + K + (500 if cold else 0)
        if cold:
            held = sorted(random.Random(base).sample(range(K), K // 5))
            test = M.make_dataset(lang, 300, base + 3, need=held)
        else:
            test = M.make_dataset(lang, 300, base + 3)
        r = json.load(open(f))
        assert r["ref_len"] == [len(t["prog"]) for t in test], f
        if cold:
            assert r["held_out"] == [lang.names[k] for k in held] and all(any(s in held for s in t["prog"]) for t in test)
        files += 1
        for arm, v in r["results"].items():
            for t, c, p in zip(test, v["cands"], v["progs"]):
                assert (c is None) == (p is None)
                if p is not None:
                    assert 1 <= c <= 1000 and len(p) <= M.MAXLEN
                    assert [lang.run([lang.tok[x] for x in p], a) for a in t["ins"]] == t["outs"], (f, arm)
                    n += 1
print(f"{files} result files, {n} reported solutions re-executed on regenerated tasks, all correct")
