"""Kill-test 2 (exploratory, after study 29; proposed in an outside review): does looking up the partner of each
new value (b = y ^ a for XOR, y - a for ADD, a - y or y + a for SUB) make the bit-vector search better per CPU
second? Development tasks of study 29 (seed 100, 40 per cell, 5 and 4 lines), orders 1-3, scorer of seed 100;
arms plain, plain with the look-up, gen, gen with the look-up; 3 CPU s; right on 20 fresh inputs. Kill
criterion, fixed before the run: the look-up is dropped unless plain with it beats plain on 5-line tasks by more
than 10 points at 1 s or at 3 s. python3 killtest2.py -> results/killtest2.json"""
import json
import os

import numpy as np

import run29
import vocab
import xe


def boot(d, seed=2, n=10000):
    rng = np.random.default_rng(seed)
    bs = d[rng.integers(0, len(d), (n, len(d)))].mean(1)
    return [round(100 * float(d.mean()), 1), round(100 * float(np.percentile(bs, 2.5)), 1), round(100 * float(np.percentile(bs, 97.5)), 1)]


def main():
    V = run29.V_("bv")
    E = xe.Engine(V)
    E.set_lazy(True)
    A = run29.Arms(E, "bv", 100)
    ts = run29.load_tasks("bv", "dev")
    rows = {}
    for L in run29.cells("bv"):
        idx = [i for i, t in enumerate(ts) if len(t["prog"]) == L][:40]
        for arm in ("plain", "plain_p", "gen", "gen_p"):
            for i in idx:
                t, fr = ts[i], run29.fresh(V, ts[i], i)
                for k in (1, 2, 3):
                    model = arm.startswith("gen")
                    if model:
                        A.scorer("gen")
                    E.lib.xe_set_partner(int(arm.endswith("_p")))
                    r = E.search(t, model=model, zref=-3, maxl=L, time_limit=3.0, perm=vocab.order(V, k))
                    E.lib.xe_set_partner(0)
                    ok = r["prog"] is not None and vocab.check(V, t, r["prog"]) and vocab.right_on(V, t, r["prog"], fr)
                    rows.setdefault((L, arm, i), []).append((ok, r["cpu"], r["partner_hits"]))
            print(L, arm, "done", flush=True)
    out = {}
    for L in run29.cells("bv"):
        idx = sorted({i for (l, _, i) in rows if l == L})
        for b in (1.0, 3.0):
            per = {arm: np.array([np.mean([ok and c <= b for ok, c, _ in rows[(L, arm, i)]]) for i in idx]) for arm in ("plain", "plain_p", "gen", "gen_p")}
            out[f"{L} lines, {b:g} s"] = {**{arm: round(100 * float(v.mean()), 1) for arm, v in per.items()},
                                          "plain_p - plain": boot(per["plain_p"] - per["plain"]), "gen_p - gen": boot(per["gen_p"] - per["gen"])}
        out[f"{L} lines, runs found by the look-up"] = {arm: int(sum(h > 0 for i in idx for _, _, h in rows[(L, arm, i)])) for arm in ("plain_p", "gen_p")}
    gain = max(out[f"5 lines, {b:g} s"]["plain_p - plain"][0] for b in (1.0, 3.0))
    out["verdict"] = "kept (more than +10 points)" if gain > 10 else f"dropped (best gain {gain:+.1f} points, needed more than +10)"
    json.dump(out, open(os.path.join(run29.RES, "killtest2.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
