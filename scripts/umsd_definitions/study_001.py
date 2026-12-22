"""UMSD-DEFINITIONS-001: the registered Phase 2 study (docs/prereg_umsd_definitions_001.md).

    python3 scripts/umsd_definitions/study_001.py --out <dir> --etp <etp data dir> --table <packed table> [--dev]

Four disjoint corpora of true laws (source, two transfer targets, held-out), three definition cycles on the growing source,
and the same pipeline on random corpora matched law by law. One JSON line per corpus set; finished ones are skipped.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import statistics
import sys
import tempfile
import time
from collections import defaultdict
from multiprocessing import Pool

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
import definition_mdl as D  # noqa: E402
import definition_transfer as T  # noqa: E402
import etp_laws as E  # noqa: E402

STUDY = "UMSD-DEFINITIONS-001"
TABLE_SHA256 = "8436e0f18646f2cda99313a803431d3b86913ea54403a3caa77c99401cb5a0ea"
NAMES = ("source", "target_1", "target_2", "heldout")
THEORIES, LAWS, CYCLES = 5, 24, 3                       # per corpus: 5 theories x 24 laws; the source comes in 3 batches
MIN_CONSEQUENCES = 60
SEED, NULL_SEED, NULLS = 42001, 42100, 200
DEV_SEED, DEV_NULL_SEED, DEV_NULLS = 990_301, 990_400, 6


def shape(f: tuple) -> tuple:
    """What a random law is matched on: operations and depth of each side (sides in either order) and variables."""
    ops = lambda t: 0 if t[0] == "var" else 1 + sum(ops(a) for a in t[2])
    _, a, b = f[2]
    return tuple(sorted([(ops(a), D.depth(a)), (ops(b), D.depth(b))])) + (len(f[1]),)


def corpora(laws, table, side, seed) -> dict:
    """Per corpus: 5 theories, 24 of each one's proved consequences among the laws of this side. No law twice."""
    rng = random.Random(seed)
    out_of = lambda i: [j for j in side if j not in (0, i) and table[i * E.N + j] == E.TRUE]
    order = [i for i in side if i != 0 and table[i * E.N + 1] != E.TRUE]
    rng.shuffle(order)
    used: set = set()
    out = {n: [] for n in NAMES}
    theories = {n: [] for n in NAMES}
    slots = [n for _ in range(THEORIES) for n in NAMES]
    for i in order:
        if not slots:
            break
        cons = out_of(i)
        free = [j for j in cons if j not in used]
        if len(cons) < MIN_CONSEQUENCES or len(free) < LAWS:
            continue
        name = slots.pop(0)
        take = rng.sample(free, LAWS)
        used |= set(take)
        out[name] += take
        theories[name].append(i)
    if slots:
        raise SystemExit("not enough theories")
    for n in NAMES:
        rng.shuffle(out[n])
    return {"laws": out, "theories": theories}


def matched(real: dict, laws, side, seed) -> dict:
    """A random law of the same shape for every law of the real corpora, no law twice."""
    rng = random.Random(seed)
    pool = defaultdict(list)
    for j in side:
        if j != 0:
            pool[shape(laws[j])].append(j)
    for v in pool.values():
        rng.shuffle(v)
    return {n: [pool[shape(laws[j])].pop() for j in real[n]] for n in NAMES}


def held_saving(defs: list, heldout: list, m) -> dict:
    """Share of the held-out corpus's cost that the admitted definitions save (their declarations not charged, since the
    source and targets already paid for them; the charged figure is given too)."""
    before = sum(D.formula_cost(f, m) for f in heldout)
    out = heldout
    for d in defs:
        out = [D.rewrite(f, d.name, d.body) for f in out]
    after = sum(D.formula_cost(f, m) for f in out)
    declared = sum(D.definition_cost(D.Candidate(d.body), m) for d in defs)
    return {"before": before, "after": after, "share": (before - after) / before, "net": before - after - declared}


def pipeline(corpus: dict, models) -> dict:
    """Three cycles on the growing source under both cost models, transfer after each, then the held-out corpus."""
    src = corpus["source"]
    step = len(src) // CYCLES
    live, live_b, cycles = [], [], []
    with tempfile.TemporaryDirectory() as tmp:
        ledger = T.StrategyLedger(os.path.join(tmp, "transfer.jsonl"))
        for c in range(1, CYCLES + 1):
            seen = src[:step * c] if c < CYCLES else src
            before = {d.name: d.body for d in live}
            r = D.audited_cycle(seen, live, c, models, ledger.rejected(), [["mul", 2]], live_b)
            live, live_b = r["live"], r["live_b"]
            tr = T.apply_transfer(live, seen, [corpus["target_1"], corpus["target_2"]], D.MODEL_A, ledger, c)
            live = [d for d in live if d.status != "RETIRED"]
            acc = D.accept_cycle(corpus["heldout"], before, {d.name: d.body for d in live}, models, D.MODEL_A)
            cycles.append({"cycle": c, "statements": len(seen), "admitted": r["admitted"], "retired": [d.name for d in r["retired"]],
                           "provisional": len(tr["results"]), "transferred": sum(x["transferred"] for x in tr["results"]),
                           "transfer": tr["results"], "rate": tr["rate"], "audit": r["audit"], "accept": acc,
                           "possibly_equivalent": r["possibly_equivalent"], "live": {d.name: repr(d.body) for d in live}})
        kill = D.kill(ledger.rates())
    prov, ok = sum(c["provisional"] for c in cycles), sum(c["transferred"] for c in cycles)
    return {"cycles": cycles, "provisional": prov, "transferred": ok, "kill": kill,
            "source": held_saving(live, src, D.MODEL_A), "heldout": held_saving(live, corpus["heldout"], D.MODEL_A)}


_CTX: dict = {}


def _init(laws, models):
    _CTX.update(laws=laws, models=models)


def _item(job):
    label, ids = job
    t = time.time()
    r = pipeline({n: [_CTX["laws"][j] for j in ids[n]] for n in NAMES}, _CTX["models"])
    return {"label": label, "laws": ids, **r, "seconds": round(time.time() - t, 2)}


def code_hashes() -> dict:
    return {f: E.sha256_file(os.path.join(ROOT, f)) for f in (
        "scripts/umsd_definitions/study_001.py", "src/definition_mdl.py", "src/definition_transfer.py", "src/etp_laws.py",
        "src/holdout_tiers.py", "src/skeleton_store.py")}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--etp", required=True)
    ap.add_argument("--table", required=True)
    ap.add_argument("--dev", action="store_true")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    laws = E.load_laws(os.path.join(args.etp, "equations.txt"))
    if E.sha256_file(args.table) != TABLE_SHA256:
        raise SystemExit("the packed table is not the registered one")
    with open(args.table, "rb") as f:
        table = f.read()
    side = [i for i, s in enumerate(E.split(laws)) if s == ("dev" if args.dev else "test")]
    seed, null_seed, nulls = (DEV_SEED, DEV_NULL_SEED, DEV_NULLS) if args.dev else (SEED, NULL_SEED, NULLS)
    real = corpora(laws, table, side, seed)
    head = os.path.join(args.out, "corpora.json")
    doc = {"study": STUDY, "dev": args.dev, "code_sha256": code_hashes(), "model_sha256": [D.cost_model_hash(m) for m in
           (D.MODEL_A, D.MODEL_B)], **real}
    if os.path.exists(head):
        if json.load(open(head)) != json.loads(json.dumps(doc)):
            raise SystemExit("the code or the corpora changed since the run began")
    else:
        with open(head, "w") as f:
            json.dump(doc, f, indent=1)
    path = os.path.join(args.out, "pipelines.jsonl")
    done = set()
    if os.path.exists(path):
        done = {json.loads(x)["label"] for x in open(path) if x.endswith("\n")}
    jobs = [("real", real["laws"])] + [(f"null-{k:03d}", matched(real["laws"], laws, side, null_seed + k)) for k in range(nulls)]
    jobs = [j for j in jobs if j[0] not in done]
    models = D.finite_models([("mul", 2)], [], 2)
    with Pool(2, _init, (laws, models)) as pool:
        for r in pool.imap_unordered(_item, jobs):
            with open(path, "a") as f:
                f.write(json.dumps(r, sort_keys=True) + "\n")
            print(r["label"], r["provisional"], r["transferred"], round(r["heldout"]["share"], 4), r["seconds"], flush=True)
    rows = [json.loads(x) for x in open(path)]
    r = next(x for x in rows if x["label"] == "real")
    ns = [x["heldout"]["share"] for x in rows if x["label"] != "real"]
    print(json.dumps({"real_share": r["heldout"]["share"], "null_median": statistics.median(ns), "null_at_least_real":
                      sum(x >= r["heldout"]["share"] for x in ns), "nulls": len(ns), "provisional": r["provisional"],
                      "transferred": r["transferred"], "jaccard": [c["audit"]["jaccard"] for c in r["cycles"]]}))


if __name__ == "__main__":
    main()
