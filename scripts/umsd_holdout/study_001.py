"""UMSD-HOLDOUT-001: the registered Phase 1 study (docs/prereg_umsd_holdout_001.md).

    python3 scripts/umsd_holdout/study_001.py <stage> --out <dir> --etp <etp data dir> --table <packed table> [--dev]

Stages, in order: sample, adversary, proposers, confirm, certify (needs LEAN). Each appends one JSON line per finished
item and skips the items already there, so an interrupted stage goes on where it stopped; every item's result depends on
its own registered seeds only (level 2 also on the machine's speed). --dev uses development laws, development seeds and small
samples, and never the test laws.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import os
import random
import sys
import time
from multiprocessing import Pool

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
import etp_laws as E  # noqa: E402
import holdout_tiers as H  # noqa: E402
from umsd import axiom_proposer_v3 as V  # noqa: E402

STUDY = "UMSD-HOLDOUT-001"
TABLE_SHA256 = "8436e0f18646f2cda99313a803431d3b86913ea54403a3caa77c99401cb5a0ea"
SIG = H.Signature((("mul", 2),))
SIZES = {"random_false": 200, "hard_false": 60, "true": 60, "theories": 40}
DEV_SIZES = {"random_false": 20, "hard_false": 4, "true": 4, "theories": 4}
SEEDS = {"sample": 41001, "theories": 41002}
DEV_SEEDS = {"sample": 990_201, "theories": 990_202}
L3_SEEDS = H.study_seeds(STUDY, 3)                     # two for the adversary arm, the third inside version 0.3
LOOP_BUDGETS = dict(H.BUDGETS, L2_calls=3, L3_restarts=100)
HARD_DRAWS = 50_000
MIN_MODELS = 4
H2_SIZES, H2_TRIES = (4, 5), 20


def sha(path):
    return E.sha256_file(path)


def law_schema(f: tuple) -> dict:
    def t(x):
        return {"variable": x[1]} if x[0] == "var" else {"apply": {"symbol": x[1], "arguments": [t(a) for a in x[2]]}}
    return {"forall": {"variables": list(f[1]), "body": {"equals": [t(f[2][1]), t(f[2][2])]}}}


def candidate(laws, i, j) -> dict:
    with open(H.REGRESSION_FIXTURE) as fh:
        c = json.load(fh)["candidates"][0]
    c["candidate_id"] = f"ETP-E{i + 1}-E{j + 1}"
    c["definition"]["name"] = f"Magmas satisfying law {i + 1} of the Equational Theories Project"
    c["axioms"] = [{"id": f"E{i + 1}", "kind": "axiom", "label": f"Law {i + 1}", "formula": law_schema(laws[i])}]
    cons = c["predicted_consequences"][0]
    c["predicted_consequences"] = [dict(cons, id=f"C-E{j + 1}", label=f"Law {j + 1}", uses_axioms=[f"E{i + 1}"],
                                        statement=law_schema(laws[j]))]
    return c


def conjecture(laws, i, j) -> H.Conjecture:
    return H.Conjecture(f"ETP-E{i + 1}-E{j + 1}", f"C-E{j + 1}", SIG, ((f"E{i + 1}", laws[i]),), laws[j])


_CLASSES: list = []


def small_magmas() -> list[tuple[int, tuple]]:
    """The 10 + 3,330 magmas of size 2 and 3, one per isomorphism class (smallest encoding), in order."""
    if not _CLASSES:
        for n in (2, 3):
            perms = list(itertools.permutations(range(n)))
            for t in itertools.product(range(n), repeat=n * n):
                enc = bytes(t)
                if all(H._relabel(SIG, {"mul": t}, n, p) >= enc for p in perms):
                    _CLASSES.append((n, t))
    return _CLASSES


def small_models(f: tuple) -> list[tuple[int, tuple]]:
    return [(n, t) for n, t in small_magmas() if H.holds(f, {"mul": t}, n)]


class Data:
    def __init__(self, args):
        self.laws = E.load_laws(os.path.join(args.etp, "equations.txt"))
        if sha(args.table) != TABLE_SHA256:
            raise SystemExit("the packed table is not the registered one")
        with open(args.table, "rb") as f:
            self.table = f.read()
        side = "dev" if args.dev else "test"
        self.side = [i for i, s in enumerate(E.split(self.laws)) if s == side]
        self.theories = [i for i in self.side if i != 0 and self.outcome(i, 1) != E.TRUE]   # has a model of size > 1
        self.key = {E.key(f): i for i, f in enumerate(self.laws)}

    def outcome(self, i, j):
        return self.table[i * E.N + j]


# ------------------------------------------------------------------------------------------------ files
def lines(path):
    if not os.path.exists(path):
        return []
    with open(path) as f:
        return [json.loads(x) for x in f if x.endswith("\n")]


def append(path, rec):
    with open(path, "a") as f:
        f.write(json.dumps(rec, sort_keys=True) + "\n")
        f.flush()
        os.fsync(f.fileno())


def code_hashes(args) -> dict:
    files = ["scripts/umsd_holdout/study_001.py", "src/holdout_tiers.py", "src/etp_laws.py",
             "src/umsd/axiom_proposer_v3.py", "src/umsd/axiom_proposers.py"]
    files += sorted(f"src/adversary_gen/{x}" for x in os.listdir(os.path.join(ROOT, "src/adversary_gen"))
                    if x.endswith((".c", ".h")) or x == "Makefile")
    return {f: sha(os.path.join(ROOT, f)) for f in files}


# ------------------------------------------------------------------------------------------------ stages
def sample(args, d: Data):
    path = os.path.join(args.out, "sample.json")
    if os.path.exists(path):
        raise SystemExit(f"{path} exists: the sample is drawn once")
    size, seeds = (DEV_SIZES, DEV_SEEDS) if args.dev else (SIZES, SEEDS)
    rng = random.Random(seeds["sample"])
    seen: set = set()

    def draw(want):
        while True:
            i, j = rng.choice(d.theories), rng.choice(d.side)
            if j != 0 and i != j and (i, j) not in seen and d.outcome(i, j) == want:
                seen.add((i, j))
                return i, j
    out = {"study": STUDY, "dev": args.dev, "seeds": seeds, "code_sha256": code_hashes(args),
           "random_false": [draw(E.FALSE) for _ in range(size["random_false"])],
           "true": [draw(E.TRUE) for _ in range(size["true"])], "hard_false": [], "hard_draws": 0}
    while len(out["hard_false"]) < size["hard_false"] and out["hard_draws"] < HARD_DRAWS:
        i, j = draw(E.FALSE)
        out["hard_draws"] += 1
        if H.level_l1(conjecture(d.laws, i, j))["verdict"] == "EXHAUSTED":
            out["hard_false"].append((i, j))
    rng = random.Random(seeds["theories"])
    order = list(d.theories)
    rng.shuffle(order)
    out["theories"] = []
    for i in order:
        if len(out["theories"]) == size["theories"]:
            break
        ms = small_models(d.laws[i])
        if len(ms) >= MIN_MODELS:
            out["theories"].append({"law": i, "small_models": len(ms), "training": rng.sample(ms, 2)})
    with open(path, "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({k: len(v) if isinstance(v, list) else v for k, v in out.items() if k != "code_sha256"}))


def _adversary_item(job):
    arm, i, j, laws_i, laws_j, seeds = job
    t = time.time()
    conj = H.Conjecture(f"ETP-E{i + 1}-E{j + 1}", f"C-E{j + 1}", SIG, ((f"E{i + 1}", laws_i),), laws_j)
    res = H.search(conj, seeds)
    return {"arm": arm, "i": i, "j": j, "seconds": round(time.time() - t, 2), **res}


def adversary(args, d: Data):
    s = json.load(open(os.path.join(args.out, "sample.json")))
    path = os.path.join(args.out, "adversary.jsonl")
    done = {(r["arm"], r["i"], r["j"]) for r in lines(path)}
    seeds = [990_001, 990_002] if args.dev else L3_SEEDS[:2]
    jobs = [(arm, i, j, d.laws[i], d.laws[j], seeds) for arm in ("random_false", "hard_false", "true") for i, j in s[arm]
            if (arm, i, j) not in done]
    with Pool(2) as pool:
        for k, r in enumerate(pool.imap_unordered(_adversary_item, jobs), 1):
            append(path, r)
            print(f"{k}/{len(jobs)}", r["arm"], r["i"] + 1, r["j"] + 1, r["status"], r["seconds"], flush=True)


def _proposer_item(job):
    i, law, training, seeds = job
    tables = [(n, tuple(t)) for n, t in training]
    t = time.time()
    v2 = V.propose_v2(tables)["admitted"]
    v3 = V.propose_v3([(f"E{i + 1}", law)], tables, seeds, budgets=LOOP_BUDGETS)
    return {"law": i, "v2": v2, "v3": v3["admitted"], "rounds": v3["rounds"], "refuted": v3["refuted"],
            "tables": v3["tables"], "statuses": v3["statuses"], "seconds": round(time.time() - t, 2)}


def proposers(args, d: Data):
    s = json.load(open(os.path.join(args.out, "sample.json")))
    path = os.path.join(args.out, "proposers.jsonl")
    done = {r["law"] for r in lines(path)}
    seeds = [990_003] if args.dev else L3_SEEDS[2:]
    jobs = [(t["law"], d.laws[t["law"]], t["training"], seeds) for t in s["theories"] if t["law"] not in done]
    with Pool(2) as pool:
        for k, r in enumerate(pool.imap_unordered(_proposer_item, jobs), 1):
            append(path, r)
            print(f"{k}/{len(jobs)} law {r['law'] + 1}: v0.2 {len(r['v2'])} v0.3 {len(r['v3'])} {r['seconds']} s", flush=True)


def confirm(args, d: Data):
    """One fresh algebra of size 4 or 5 per theory, used once, against version 0.3's admitted laws."""
    path = os.path.join(args.out, "confirm.json")
    if os.path.exists(path):
        raise SystemExit(f"{path} exists: a confirmation set is used once")
    s = json.load(open(os.path.join(args.out, "sample.json")))
    props = {r["law"]: r for r in lines(os.path.join(args.out, "proposers.jsonl"))}
    if set(props) != {t["law"] for t in s["theories"]}:
        raise SystemExit("run the proposers first")
    trivial = E.parse_law("x = y")
    ledger = H.AlgebraHoldoutLedger(os.path.join(args.out, "h2_ledger.jsonl"))
    members, by_law, keys = [], {}, []
    for t in s["theories"]:
        i = t["law"]
        trained = {H.algebra_digest(SIG, {"mul": tuple(x)}, n) for n, x in props[i]["tables"]}
        conj = H.Conjecture("H2", "NONTRIVIAL", SIG, ((f"E{i + 1}", d.laws[i]),), trivial)
        base = 990_100 if args.dev else None
        for k in range(H2_TRIES):
            seed = base + k if base else H.study_seeds(f"{STUDY}:H2:{i + 1}", k + 1)[k]
            r = H.level_l3(conj, seed, budgets=dict(H.BUDGETS, L3_sizes=H2_SIZES, L3_restarts=1_000))
            if r["verdict"] != "WITNESS":
                continue
            m = (SIG, {"mul": tuple(r["structure"]["mul"])}, r["n"])
            key = ledger._member_key(*m)
            if key in trained or any(ledger._match(key, x) for x in keys + sorted(H.calibration_digests())):
                continue
            members.append(m)
            keys.append(key)
            by_law[i] = {"n": r["n"], "table": r["structure"]["mul"], "seed": seed}
            break
    ledger.use("axiom-proposer-0.3" + ("-dev" if args.dev else ""), members)
    out = {"members": by_law, "without_a_member": [t["law"] for t in s["theories"] if t["law"] not in by_law], "falsified": {}}
    for i, m in by_law.items():
        bad = [f for f in props[i]["v3"] if not H.holds(H.parse_formula(f), {"mul": tuple(m["table"])}, m["n"])]
        out["falsified"][i] = bad
    with open(path, "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({"members": len(by_law), "without": len(out["without_a_member"]),
                      "falsified": sum(len(v) for v in out["falsified"].values())}))


def _certify_item(job):
    arm, i, j, cand, witness, lean = job
    t = time.time()
    r = H.certify(cand, f"C-E{j + 1}", witness, lean)
    return {"arm": arm, "i": i, "j": j, "n": witness["n"], "certified": r["certified"],
            "certification": r["certification"], "certificate_sha256": r.get("certificate_sha256"),
            "seconds": round(time.time() - t, 2)}


def certify(args, d: Data):
    lean = os.environ.get("LEAN")
    if not lean:
        raise SystemExit("set LEAN to the Lean 4.19.0 binary")
    path = os.path.join(args.out, "certified.jsonl")
    done = {(r["arm"], r["i"], r["j"]) for r in lines(path)}
    jobs = [(r["arm"], r["i"], r["j"], candidate(d.laws, r["i"], r["j"]), r["witness"], lean)
            for r in lines(os.path.join(args.out, "adversary.jsonl")) if r["refuted"] and (r["arm"], r["i"], r["j"]) not in done]
    with Pool(2) as pool:
        for k, r in enumerate(pool.imap_unordered(_certify_item, jobs), 1):
            append(path, r)
            print(f"{k}/{len(jobs)}", r["arm"], "n", r["n"], r["certified"], r["seconds"], flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("stage", choices=["sample", "adversary", "proposers", "confirm", "certify"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--etp", required=True)
    ap.add_argument("--table", required=True)
    ap.add_argument("--dev", action="store_true")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    if args.stage != "sample":
        made = json.load(open(os.path.join(args.out, "sample.json")))
        if made["code_sha256"] != code_hashes(args) or made["dev"] != args.dev:
            raise SystemExit("the code or the mode changed since the sample was drawn")
    globals()[args.stage](args, Data(args))


if __name__ == "__main__":
    main()
