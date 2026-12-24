"""Exploratory active example ordering, exact fits and accelerator parity.

Run with PYTHONPATH=src OPENBLAS_NUM_THREADS=1 python scripts/bench_witness_search.py
[--cuda] [--rows FILE]. CPU plans require a C compiler, CUDA plans require CuPy.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from statistics import median
import time

import numpy as np

from scientia_x.proposer_benchmark import TARGETS
from scientia_x.proposers import DiscoveryProblem, evaluate_expression
from scientia_x.verification import verify_polynomial_equivalence
from scientia_x.witness_memory import Memory, keys, transition
from scientia_x.witness_search import (_counts, _inputs, challenge, search, teach, verify)
from scientia_x.witness_kernel import screen
from scientia_x.witness_tuning import tune

SEED = 12232026
ROWS = 24


def task(seed, split):
    rng = np.random.default_rng(seed)
    if split == "repository":
        # Reuse the repository's six ASTs, but on integer rows.
        names = ("x", "y")
        expr = TARGETS[seed % len(TARGETS)][1]
    else:
        d = {"train": (3, 5)[seed % 2], "shift": 6, "binary": 3, "tuning": 8}[split]
        names = tuple("abcdefgh"[:d])
        a, b, c = (("var", str(v)) for v in rng.choice(names, size=3, replace=False))
        if split == "train":
            expr = (("add", a, b), ("sub", a, b), ("mul", a, b),
                    ("add", ("mul", a, a), b))[seed % 4]
        else:
            expr = (("mul", ("add", a, b), c), ("sub", a, ("mul", b, c)),
                    ("mul", ("mul", a, b), c), ("add", ("sub", a, b), c))[seed % 4]
    # The binary split intentionally permits aliases. Further observations
    # outside the original support require a real oracle in deployment.
    if split == "binary":
        data = rng.integers(0, 2, (ROWS, len(names)))
    else:
        radius = 15 if split == "shift" else 4
        data = rng.integers(-radius, radius+1, (ROWS, len(names)))
        data[rng.random(ROWS) < 0.45] = 0
        # Mix clustered and informative observations, with no chosen order.
        idx = rng.choice(ROWS, size=6, replace=False)
        data[idx] = rng.integers(-1, 2, (6, len(names)))
    rows = tuple(dict(zip(names, map(int, row))) for row in data)
    y = tuple(evaluate_expression(expr, row) for row in rows)
    return DiscoveryProblem(str(seed), names, rows, y, target_name="response"), expr


def train(base_seed):
    base = Memory.empty()
    checks = 0
    start = time.perf_counter_ns()
    for i in range(240):
        p, _ = task(base_seed + i, "train")
        checks += teach(base, p, mode="uniform", prefix=i % 3, seed=base_seed * 2 + i)
    report = {"shared": {"checks": checks, "writes": base.writes,
                         "ms": (time.perf_counter_ns()-start)/1e6}}
    models = {}
    for mode in ("uniform", "ucb"):
        model = base.fork()
        checks = 0
        start = time.perf_counter_ns()
        for i in range(240, 480):
            p, _ = task(base_seed + i, "train")
            checks += teach(model, p, mode=mode, prefix=i % 3, seed=base_seed * 2 + i)
        report[mode] = {"checks": checks, "writes": model.writes - base.writes,
                        "ms": (time.perf_counter_ns()-start)/1e6}
        raw, pin = model.snapshot()
        report[mode]["checkpoint_sha256"] = pin
        models[mode] = Memory.restore(raw, expected_digest=pin)
    if report["uniform"]["checks"] != report["ucb"]["checks"]:
        raise ArithmeticError("unmatched screening budgets")
    return models, report


def diagnose(p, model):
    # This is evaluator-only. Never pass the table of action labels to search.
    space, rows, goals, _ = _inputs(p)
    counts = _counts(space, np.arange(len(space.trees)))
    batch = keys(rows[:, :len(p.variable_names)], goals, counts)
    predictions = model.predict(batch)[:, :4]
    actual = []
    sizes = []
    for row, y in zip(rows, goals):
        ids = np.flatnonzero(screen(space.words, row, int(y)))
        actual.append(transition(counts, _counts(space, ids)))
        sizes.append(len(ids))
    return {"mse": float(np.mean((predictions - actual)**2)),
            "constant_mse": float(np.mean((predictions.mean(axis=0) - actual)**2)),
            "distinct_keys": len(np.unique(batch, axis=0)),
            "distinct_transitions": len(np.unique(actual, axis=0)),
            "predicted_spread": float(predictions.var(axis=0).sum()),
            "oracle_first_survivors": min(sizes), "diagnostic_checks": len(sizes)*len(space.trees)}


def summarize(rows, names):
    totals = {}
    for name in names:
        arm = [r["arms"][name] for r in rows]
        totals[name] = {"checks": sum(x["checks"] for x in arm),
                        "median_search_us": round(median(x["search_ns"] for x in arm)/1e3, 2),
                        "median_verified_us": round(median(
                            (x["search_ns"]+x["verify_ns"]) for x in arm)/1e3, 2)}
    return {"tasks": len(rows), "dense_checks": sum(r["dense"] for r in rows),
            "floor": sum(r["floor"] for r in rows),
            "identifiable": sum(r["verdict"] == "ONE_POLYNOMIAL_IN_GRAMMAR" for r in rows),
            "ambiguous": sum(r["verdict"] == "AMBIGUOUS" for r in rows),
            "mean_first_step_mse": round(float(np.mean([r["probe"]["mse"] for r in rows])), 5),
            "mean_constant_mse": round(float(np.mean([r["probe"]["constant_mse"] for r in rows])), 5),
            "zero_prediction_spread_tasks": sum(r["probe"]["predicted_spread"] < 1e-12
                                                 for r in rows),
            "arms": totals}


def paired(rows, a, b):
    # Descriptive paired task bootstrap, conditional on this one training run.
    rng = np.random.default_rng(SEED)
    values = np.asarray([[r["arms"][arm]["checks"] for arm in (a, b)] for r in rows])
    sample = values[rng.integers(len(rows), size=(2000, len(rows)))].sum(axis=1)
    delta = 100 * (1 - sample[:, 0] / sample[:, 1])
    return {"wins": int(sum(x < y for x, y in values)), "ties": int(sum(x == y for x, y in values)),
            "losses": int(sum(x > y for x, y in values)),
            "saved_pct": round(float(100*(1-values[:, 0].sum()/values[:, 1].sum())), 3),
            "bootstrap95_pct": np.round(np.percentile(delta, [2.5, 97.5]), 3).tolist()}


def run(cuda=False, *, base_seed=SEED):
    tuning = tune(task(base_seed+50_000, "tuning")[0], cuda=cuda)
    plan = tuning["selected"]
    models, training = train(base_seed)
    m = models["uniform"]
    policies = {
        "input": ("input", None, False), "random": ("random", None, False),
        "magnitude": ("magnitude", None, False), "diversity": ("diversity", None, False),
        "cold": ("predict", Memory.empty(), True), "frozen": ("predict", m, False),
        "adaptive": ("predict", m, True), "reward_uniform": ("bandit", m, False),
        "reward_ucb": ("bandit", models["ucb"], False),
        "predict_ucb": ("predict", models["ucb"], False),
        "predict_once": ("predict", models["ucb"], False),
        "numpy_magnitude": ("magnitude", None, False),
        "unfused_magnitude": ("magnitude", None, False),
    }
    names = list(policies)
    results, rows = {}, []
    survivors = []
    for j, split in enumerate(("repository", "shift", "binary")):
        part = []
        for i in range(48):
            seed = base_seed + 10000 * (1+j) + i
            p, expr = task(seed, split)
            space = _inputs(p)[0]
            arms = {}
            reference = None
            k = i % len(names)
            for name in names[k:] + names[:k]:
                policy, memory, adapt = policies[name]
                start = time.perf_counter_ns()
                result = search(p, policy=policy, memory=memory, adapt=adapt,
                                plan="numpy" if name == "numpy_magnitude" else plan, seed=seed,
                                fuse=name != "unfused_magnitude", decisions=1 if name=="predict_once" else 3)
                middle = time.perf_counter_ns()
                actual = verify(p, result.receipt)
                end = time.perf_counter_ns()
                if reference is None:
                    reference = actual
                if not actual or actual != reference:
                    raise ArithmeticError("different survivor sets")
                arms[name] = {"checks": result.receipt.checks, "search_ns": middle-start,
                              "verify_ns": end-middle, "prefix": result.receipt.order[:3]}
            if len({arms[a]["checks"] for a in ("magnitude", "numpy_magnitude", "unfused_magnitude")}) != 1:
                raise ArithmeticError("fusion changed charged work")
            decision = challenge(p, result.receipt)
            if decision["status"] == "ONE_POLYNOMIAL_IN_GRAMMAR":
                if verify_polynomial_equivalence(actual[0], expr, variables=p.variable_names).status != "VERIFIED_EQUIVALENT":
                    raise ArithmeticError("incorrect identification")
            elif decision["status"] != "AMBIGUOUS":
                raise ArithmeticError("missing target")
            row = {"seed": seed, "split": split, "digest": result.receipt.problem_digest,
                   "dense": ROWS * len(space.trees), "floor": len(space.trees)+(ROWS-1)*len(actual),
                   "survivors": len(actual), "verdict": decision["status"], "arms": arms,
                   "probe": diagnose(p, m)}
            survivors.append([row["digest"], reference])
            part.append(row)
        rows.extend(part)
        results[split] = summarize(part, names)
    results["pooled"] = summarize(rows, names)
    comparisons = [("adaptive", "input"), ("adaptive", "random"),
                   ("adaptive", "magnitude"), ("adaptive", "diversity"), ("adaptive", "frozen"),
                   ("reward_ucb", "reward_uniform"), ("predict_ucb", "frozen"),
                   ("predict_ucb", "magnitude"), ("predict_ucb", "input"),
                   ("predict_once", "predict_ucb")]
    stable = [[r["digest"], r["verdict"], r["survivors"],
               {a:r["arms"][a]["checks"] for a in names}] for r in rows]
    return {"protocol": "witness-search-exploratory-001", "seed": base_seed,
            "survivors_sha256": hashlib.sha256(json.dumps(survivors, sort_keys=True).encode()).hexdigest(),
            "result_sha256": hashlib.sha256(json.dumps(stable, sort_keys=True).encode()).hexdigest(),
            "training": training, "memory_bytes": m.nbytes, "kernel": tuning, "summaries": results,
            "comparisons": {f"{a} vs {b}": paired(rows, a, b) for a, b in comparisons}}, rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cuda", action="store_true")
    parser.add_argument("--rows", type=Path)
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args()
    report, records = run(args.cuda, base_seed=args.seed)
    if args.rows:
        args.rows.write_text("".join(json.dumps(r, allow_nan=False, sort_keys=True)+"\n" for r in records))
    print(json.dumps(report, allow_nan=False, indent=2))
