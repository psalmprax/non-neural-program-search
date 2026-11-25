"""Third study: look-ahead in the loop language. Every allowed next token is executed and a boosted-tree
scorer judges the resulting traces. Usage: python3 run3_reglook.py <seed>"""
import paths  # results are read from and written to ../results
import heapq, itertools, json, sys, time
import numpy as np
import reglang as R
from lookahead import Scorer

seed = int(sys.argv[1])
base = 9000 + 10 * seed
N_TASKS, BUDGET = 6000, 1000
train, val, test = R.make_dataset(20000, base + 1)[:N_TASKS], R.make_dataset(2000, base + 2)[:500], R.make_dataset(300, base + 3)
G = R.G


def successors(task, prefix):
    """All allowed one-token extensions that execute and survive the first-iteration pruning rule."""
    out = []
    for s in R.allowed(prefix):
        body = prefix + (s,)
        st = [R.run_body(body, x) for x in task["ins"]]
        if any(z is None for z in st) or any(z[0][:z[4]] != o[:z[4]] for z, o in zip(st, task["outs"])):
            continue
        out.append((s, st))
    return out


def obs(st):
    return [(z[0], z[1], z[2], z[3]) for z in st]


def rows_for(task, prefix, succ):
    d = len(prefix)
    hist = (prefix[-1] if d else R.START, d)
    rows = []
    for s, st in succ:
        r = tuple(task["feat"])
        for j in range(4):
            r += G([z[j] for z in st], task["outs"])
        rows.append(r + (s,) + hist)
    return rows


def dataset(tasks):
    X, y = [], []
    for t in tasks:
        body = tuple(t["prog"])
        for j in range(len(body)):
            succ = successors(t, body[:j])
            ref = [o for s, st in succ if s == body[j] for o in [obs(st)]]
            if not ref:
                continue
            X += rows_for(t, body[:j], succ)
            y += [int(obs(st) == ref[0]) for _, st in succ]
    return np.array(X, dtype=np.int64), np.array(y, dtype=np.int64)


def search(sc, task, budget, eps=0.02):
    t0 = time.time()
    tick = itertools.count()
    heap, n, ex = [], 0, 0

    def expand(prefix, nlp):
        nonlocal ex
        succ = successors(task, prefix)
        ex += len(R.allowed(prefix))
        for s, st in succ:
            if s < R.G0 and all(z[0] == o for z, o in zip(st, task["outs"])):
                return prefix + (s,)
        if len(prefix) + 1 >= R.MAXLEN or not succ:
            return None
        z = sc.logits(rows_for(task, prefix, succ))
        z = z - z.max()
        p = np.exp(z)
        p = (1 - eps) * p / p.sum() + eps / R.NT
        for (s, _), ps in zip(succ, p):
            heapq.heappush(heap, (nlp - np.log(ps), next(tick), prefix + (s,)))
        return None

    sol = expand((), 0.0)
    if sol is not None:
        return 1, ex, time.time() - t0, sol
    while heap and n < budget:
        nlp, _, prefix = heapq.heappop(heap)
        n += 1
        sol = expand(prefix, nlp)
        if sol is not None:
            return n + 1, ex, time.time() - t0, sol
    return None, ex, time.time() - t0, None


t0 = time.time()
X, y = dataset(train)
Xv, yv = dataset(val)
rows_s = time.time() - t0
t0 = time.time()
sc = Scorer().fit(X, y, Xv, yv, seed)
fit_s = time.time() - t0
res = [search(sc, t, BUDGET) for t in test]
for t, r in zip(test, res):
    if r[0] is not None:
        assert R.grammatical(list(r[3])) and [R.run_body(list(r[3]), x)[0] for x in t["ins"]] == t["outs"]
c = np.array([r[0] if r[0] is not None else 10**9 for r in res])
L = np.array([len(t["prog"]) for t in test])
json.dump({"seed": seed, "ref_len": L.tolist(), "results": {"trace/lookahead": {
    "cands": [r[0] for r in res], "execs": [r[1] for r in res], "secs": [r[2] for r in res],
    "progs": [None if r[3] is None else list(r[3]) for r in res], "fit_s": fit_s, "rows_s": rows_s, "rows": int(len(y))}}},
    open(f"results3_reglook_{seed}.json", "w"))
print(f"reglang look-ahead seed {seed}: solved@100 {np.mean(c<=100):.3f} @1000 {np.mean(c<=1000):.3f} | len3 {np.mean(c[L==3]<=1000):.2f} "
      f"len4 {np.mean(c[L==4]<=1000):.2f} len5 {np.mean(c[L==5]<=1000):.2f} | rows {len(y)} rows_s {rows_s:.0f} fit {fit_s:.0f}s search {sum(r[2] for r in res):.0f}s", flush=True)
