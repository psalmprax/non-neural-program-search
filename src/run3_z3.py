"""Third study, part E: constraint solver vs blind search run to completion, on the first tasks of a
confirmatory test set (uniform, 5 steps, seed 6). Wall-clock limit per task for both."""
import paths  # results are read from and written to ../results
import heapq, itertools, json, sys, time
from dsl import make_dataset, FUNCS, NPRIM, MAXLEN, VAL_CAP, run, NAMES
import z3syn

N, LIMIT = int(sys.argv[1]) if len(sys.argv) > 1 else 60, float(sys.argv[2]) if len(sys.argv) > 2 else 20.0
test = make_dataset(300, "uniform", 2000 + 60 + 3)[:N]


def blind_complete(task, limit):
    """Shortest-first enumeration with duplicate-state pruning, no budget, until solved or out of time."""
    t0 = time.time()
    ins, outs = task["ins"], task["outs"]
    tgt = [len(o) for o in outs]
    frontier, seen, n = [(ins, ())], {tuple(map(tuple, ins))}, 0
    for depth in range(1, MAXLEN + 1):
        nxt = []
        for cur, prefix in frontier:
            if time.time() - t0 > limit:
                return None, time.time() - t0, n
            for s in range(NPRIM):
                f, new, ok = FUNCS[s], [], True
                for x, lt in zip(cur, tgt):
                    y = f(x)
                    if len(y) < lt or (y and max(max(y), -min(y)) > VAL_CAP):
                        ok = False
                        break
                    new.append(y)
                n += 1
                if not ok:
                    continue
                if new == outs:
                    return prefix + (s,), time.time() - t0, n
                key = tuple(map(tuple, new))
                if key in seen:
                    continue
                seen.add(key)
                nxt.append((new, prefix + (s,)))
        frontier = nxt
    return None, time.time() - t0, n


out = {"n": N, "limit": LIMIT, "ref_len": [len(t["prog"]) for t in test], "z3": [], "blind_complete": []}
for i, t in enumerate(test):
    p, s, calls = z3syn.synthesize(t, LIMIT)
    assert p is None or [run(p, a) for a in t["ins"]] == t["outs"]
    out["z3"].append({"solved": p is not None, "secs": s, "calls": calls, "len": None if p is None else len(p)})
    p, s, n = blind_complete(t, LIMIT)
    assert p is None or [run(list(p), a) for a in t["ins"]] == t["outs"]
    out["blind_complete"].append({"solved": p is not None, "secs": s, "execs": n, "len": None if p is None else len(p)})
    json.dump(out, open("results3_z3.json", "w"))
    if i % 10 == 9:
        print(i + 1, "z3 solved", sum(r["solved"] for r in out["z3"]), "blind-complete solved", sum(r["solved"] for r in out["blind_complete"]), flush=True)
