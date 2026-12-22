"""Exploratory, after the registered run of UMSD-HOLDOUT-001: do the 10 hard pairs that survived have a countermodel of size 4 to 6?

    python3 scripts/umsd_holdout/posthoc_001.py --rows results/umsd_holdout_001 --etp <etp data dir> [--limit 600]

A propositional encoding (each table cell and each subterm one-hot) in place of level 2's; Z3's finite-domain solver decides it. A model
is checked by evaluation; "unsat" is the solver's word, with no proof checked. Also reported: pairs that are mirror images, and whether
the 7-element table that the Equational Theories Project gives for E1286 refutes its pairs.
"""
from __future__ import annotations

import argparse
import ast
import itertools
import json
import os
import re
import sys
import time

import z3

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, os.path.join(ROOT, "scripts", "umsd_holdout"))
import etp_laws as E  # noqa: E402
from analyse_001 import holds  # noqa: E402


def names(f):
    return [v if isinstance(v, str) else v[0] for v in f[1]]


def solve(premise, conclusion, n, limit_ms):
    """A table of size n that satisfies the premise and breaks the conclusion (None: only a nontrivial model of the premise)."""
    s, R = z3.SolverFor("QF_FD"), range(n)
    s.set("timeout", limit_ms)
    fresh = itertools.count()

    def onehot():
        k = next(fresh)
        v = [z3.Bool(f"v{k}_{c}") for c in R]
        s.add(z3.Or(v))
        for a, b in itertools.combinations(v, 2):
            s.add(z3.Or(z3.Not(a), z3.Not(b)))
        return v
    mul = [[onehot() for _ in R] for _ in R]
    true, false = z3.BoolVal(True), z3.BoolVal(False)
    const = [[true if c == a else false for c in R] for a in R]
    memo: dict = {}

    def value(t, env, tag):
        if t[0] == "var":
            return env[t[1]], ("v", tag[t[1]])
        (x, kx), (y, ky) = value(t[2][0], env, tag), value(t[2][1], env, tag)
        k = (kx, ky)
        if k not in memo:
            r = onehot()
            for a, b in itertools.product(R, R):
                if z3.is_false(x[a]) or z3.is_false(y[b]):
                    continue
                for c in R:
                    s.add(z3.Or(z3.Not(x[a]), z3.Not(y[b]), z3.Not(mul[a][b][c]), r[c]))
            memo[k] = r
        return memo[k], k
    for vs in itertools.product(R, repeat=len(names(premise))):
        env, tag = {v: const[a] for v, a in zip(names(premise), vs)}, dict(zip(names(premise), vs))
        l, r = value(premise[2][1], env, tag)[0], value(premise[2][2], env, tag)[0]
        for c in R:
            s.add(z3.Or(z3.Not(l[c]), r[c]), z3.Or(l[c], z3.Not(r[c])))
    if conclusion is not None:
        env = {v: onehot() for v in names(conclusion)}
        tag = {v: "free " + v for v in env}
        l, r = value(conclusion[2][1], env, tag)[0], value(conclusion[2][2], env, tag)[0]
        for c in R:
            s.add(z3.Or(z3.Not(l[c]), z3.Not(r[c])))
    got = str(s.check())
    if got != "sat":
        return got, None
    m = s.model()
    t = [next(c for c in R if z3.is_true(m.eval(mul[a][b][c], model_completion=True))) for a in R for b in R]
    if not holds(premise, t, n) or (conclusion is not None and holds(conclusion, t, n)):
        raise SystemExit("the encoding is wrong: its model does not check")
    return got, t


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--rows", required=True)
    ap.add_argument("--etp", required=True)
    ap.add_argument("--limit", type=int, default=600, help="seconds per solver call")
    args = ap.parse_args()
    laws = E.load_laws(os.path.join(args.etp, "equations.txt"))
    adv = [json.loads(x) for x in open(os.path.join(args.rows, "adversary.jsonl"))]
    pairs = [(r["i"], r["j"]) for r in adv if r["arm"] == "hard_false" and not r["refuted"]]
    index = {E.key(f): i for i, f in enumerate(laws)}
    mirror = lambda i: index[E.key(E.dual(laws[i]))]
    out = {"exploratory": True, "pairs": [], "mirror": {f"E{i + 1}": f"E{mirror(i) + 1}" for i, _ in pairs}}
    for i, j in pairs:
        rec = {"pair": f"E{i + 1} -> E{j + 1}", "sizes": {}}
        for n in (4, 5, 6):
            t = time.time()
            got, table = solve(laws[i], laws[j], n, 1000 * args.limit)
            rec["sizes"][n] = {"result": got, "table": table, "seconds": round(time.time() - t, 1)}
            print(rec["pair"], n, got, table, rec["sizes"][n]["seconds"], flush=True)
            if table:
                break
        out["pairs"].append(rec)
    with open(os.path.join(args.etp, "smallest_magma_examples.txt")) as f:
        text = f.read()
    m = re.search(r"^1286\b[^\[]*(\[.*\])\s*$", text, re.M)
    if m:
        t = ast.literal_eval(m.group(1))
        n = len(t)
        flat = [x for row in t for x in row]
        low = min(flat)
        flat = [x - low for x in flat]
        dual = [flat[b * n + a] for a in range(n) for b in range(n)]
        out["project_table_for_E1286"] = {"size": n, "refutes": [
            f"E{i + 1} -> E{j + 1}" for i, j in pairs if any(holds(laws[i], x, n) and not holds(laws[j], x, n) for x in (flat, dual))]}
        print(out["project_table_for_E1286"])
    with open(os.path.join(args.rows, "posthoc.json"), "w") as f:
        json.dump(out, f, indent=1)
        f.write("\n")


if __name__ == "__main__":
    main()
