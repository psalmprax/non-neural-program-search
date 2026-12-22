"""Score the saved rows of UMSD-HOLDOUT-001 against its registration (docs/prereg_umsd_holdout_001.md).

    python3 scripts/umsd_holdout/analyse_001.py --rows results/umsd_holdout_001 --etp <etp data dir> --table <packed table>

Needs numpy only through the modules it imports, no solver and no Lean: the certificates are read from certified.jsonl. Every
countermodel is checked again here by a second evaluator that shares no code with holdout_tiers.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import itertools
import json
import math
import os
import sys
from collections import Counter

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
import etp_laws as E  # noqa: E402
import holdout_tiers as H  # noqa: E402
from umsd import axiom_proposers as P  # noqa: E402


def rows(folder, name):
    path = os.path.join(folder, name)
    opener = (lambda: gzip.open(path + ".gz", "rt")) if os.path.exists(path + ".gz") else (lambda: open(path))
    with opener() as f:
        return [json.loads(x) for x in f]


def interval(k, n):
    """95% Clopper-Pearson by bisection on the binomial tail."""
    def tail(p, lo, hi):
        return sum(math.comb(n, i) * p**i * (1 - p)**(n - i) for i in range(lo, hi + 1))

    def solve(f):
        a, b = 0.0, 1.0
        for _ in range(60):
            m = (a + b) / 2
            a, b = (m, b) if f(m) else (a, m)
        return a
    return [0.0 if k == 0 else round(solve(lambda p: tail(p, k, n) < 0.025), 4),
            1.0 if k == n else round(solve(lambda p: tail(p, 0, k) > 0.025), 4)]


def holds(f, t, n):
    """The second evaluator."""
    def ev(x, env):
        return env[x[1]] if x[0] == "var" else t[ev(x[2][0], env) * n + ev(x[2][1], env)]
    names = [v if isinstance(v, str) else v[0] for v in f[1]]
    return all(ev(f[2][1], env) == ev(f[2][2], env)
               for env in (dict(zip(names, v)) for v in itertools.product(range(n), repeat=len(names))))


def analyse(folder, laws, table):
    outcome = lambda i, j: table[i * E.N + j]
    index = {E.key(f): i for i, f in enumerate(laws)}
    s = json.load(open(os.path.join(folder, "sample.json")))
    adv, cert = rows(folder, "adversary.jsonl"), {(r["arm"], r["i"], r["j"]): r for r in rows(folder, "certified.jsonl")}
    prop, conf = rows(folder, "proposers.jsonl"), json.load(open(os.path.join(folder, "confirm.json")))
    out: dict = {"arms": {}, "witnesses_failing_second_evaluator": 0}
    for arm, want in (("random_false", E.FALSE), ("hard_false", E.FALSE), ("true", E.TRUE)):
        rs = [r for r in adv if r["arm"] == arm]
        assert sorted((r["i"], r["j"]) for r in rs) == sorted(map(tuple, s[arm])) and all(outcome(r["i"], r["j"]) == want for r in rs)
        ref = [r for r in rs if r["refuted"]]
        for r in ref:
            t, n = r["witness"]["structure"]["mul"], r["witness"]["n"]
            out["witnesses_failing_second_evaluator"] += not (holds(laws[r["i"]], t, n) and not holds(laws[r["j"]], t, n))
        good = sum(cert[arm, r["i"], r["j"]]["certified"] for r in ref)
        out["arms"][arm] = {
            "pairs": len(rs), "refuted": len(ref), "certified": good, "interval95": interval(good, len(rs)),
            "by_level_and_size": {f"{a} n={b}": c for (a, b), c in sorted(Counter((r["witness"]["level"], r["witness"]["n"]) for r in ref).items())},
            "status": dict(Counter(r["status"] for r in rs)), "seconds": round(sum(r["seconds"] for r in rs)),
            "slowest_seconds": max(r["seconds"] for r in rs)}
        if arm == "hard_false":
            out["survivors"] = [{"pair": f"E{r['i'] + 1} -> E{r['j'] + 1}", **r["reach"]} for r in rs if not r["refuted"]]
    tot = {v: Counter() for v in ("v2", "v3")}
    refuted_true, per = 0, []
    for r in prop:
        i, one = r["law"], {}
        name = lambda f: index.get(E.key(H.parse_formula(f)))
        for v in tot:
            ids = [name(f) for f in r[v]]
            one[v] = Counter("outside" if j is None else {E.TRUE: "true", E.FALSE: "false", 3: "false_but_finitely_true"}.get(
                outcome(i, j), "unproved") for j in ids)
            tot[v] += one[v]
        law_of = {P._formula_digest(f): name(f) for f in r["v2"]}
        refuted_true += sum(law_of[k] is not None and outcome(i, law_of[k]) == E.TRUE for k in r["refuted"])
        per.append({"theory": f"E{i + 1}", **{v: dict(c) for v, c in one.items()}, "seconds": r["seconds"]})
    score = lambda c: c["true"] - 19 * (c["false"] + c["false_but_finitely_true"])
    out["proposers"] = {v: {**dict(c), "score": score(c)} for v, c in tot.items()}
    out["true_laws_refuted_in_v3"] = refuted_true
    out["true_laws_kept"] = tot["v3"]["true"] / tot["v2"]["true"]
    out["statuses_v3"] = dict(Counter(x for r in prop for x in r["statuses"].values()))
    seen = [r for r in prop if str(r["law"]) in conf["members"]]
    member = lambda r: conf["members"][str(r["law"])]
    out["confirmation"] = {
        "algebras": len(seen), "without": [f"E{i + 1}" for i in conf["without_a_member"]],
        "v3_laws": sum(len(r["v3"]) for r in seen), "v3_falsified": sum(len(v) for v in conf["falsified"].values()),
        "v2_laws": sum(len(r["v2"]) for r in seen),
        "v2_falsified": sum(not holds(H.parse_formula(f), member(r)["table"], member(r)["n"]) for r in seen for f in r["v2"])}
    a = out["arms"]
    out["P1"] = a["true"]["refuted"] == 0 and refuted_true == 0
    out["P2"] = a["random_false"]["certified"] >= 190
    out["P3"] = out["proposers"]["v3"]["score"] > out["proposers"]["v2"]["score"] and out["true_laws_kept"] >= 0.9
    out["theories"] = per
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    for x in ("--rows", "--etp", "--table"):
        ap.add_argument(x, required=True)
    args = ap.parse_args()
    with open(args.table, "rb") as f:
        table = f.read()
    if hashlib.sha256(table).hexdigest() != "8436e0f18646f2cda99313a803431d3b86913ea54403a3caa77c99401cb5a0ea":
        raise SystemExit("the packed table is not the registered one")
    out = analyse(args.rows, E.load_laws(os.path.join(args.etp, "equations.txt")), table)
    with open(os.path.join(args.rows, "summary.json"), "w") as f:
        json.dump(out, f, indent=1, sort_keys=True)
        f.write("\n")
    print(json.dumps({k: v for k, v in out.items() if k != "theories"}, indent=1))


if __name__ == "__main__":
    main()
