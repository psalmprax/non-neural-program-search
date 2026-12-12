"""Replay paired b64 searches. Run with PYTHONPATH=src from the repository root."""

import argparse
import json
import random
from statistics import median

import voc_b64
import vocab
import xe


SEEDS = (683, 701, 719, 743, 761)
LIMIT = 250_000


def problems():
    for length, count in ((3, 200), (4, 100)):
        for seed in SEEDS:
            rng = random.Random(seed + length * 10_000)
            order = vocab.order(voc_b64, seed)
            for _ in range(count):
                task = vocab.make_task(voc_b64, rng, length)
                visible = {k: task[k] for k in ("sig", "ins", "outs", "out_type")}
                yield visible, length, order


def benchmark(repeats):
    engine = xe.Engine(voc_b64)
    cases = list(problems())
    times = {False: [], True: []}
    engine.set_partner(True)
    try:
        for repeat in range(repeats):
            elapsed = {False: 0.0, True: 0.0}
            checks = rejections = executions = hits = 0
            for index, (task, length, order) in enumerate(cases):
                results = []
                first = bool((index + repeat) % 2)
                for enabled in (first, not first):
                    engine.set_partner_projection(enabled)
                    result = engine.search(task, maxl=length, perm=order, max_exec=LIMIT)
                    if result["error"]:
                        raise RuntimeError(result["error"])
                    elapsed[enabled] += result.pop("cpu")
                    checked = result.pop("projection_checks")
                    rejected = result.pop("projection_rejections")
                    if enabled:
                        checks += checked
                        rejections += rejected
                        executions += result["exec"]
                        hits += result["partner_hits"]
                    elif checked or rejected:
                        raise AssertionError("disabled filter reported activity")
                    results.append(result)
                if results[0] != results[1]:
                    raise AssertionError(f"search results differ on case {index}")
            if not 0 < rejections <= checks:
                raise AssertionError("missing or inconsistent projection counts")
            for enabled in times:
                times[enabled].append(elapsed[enabled])
    finally:
        engine.set_partner_projection(True)
        engine.set_partner(False)
    return {
        "cases": len(cases),
        "repeats": repeats,
        "execution_limit_per_case": LIMIT,
        "executions_per_pass": executions,
        "partner_hits_per_pass": hits,
        "checks_per_pass": checks,
        "rejections_per_pass": rejections,
        "unfiltered_cpu_seconds": times[False],
        "filtered_cpu_seconds": times[True],
        "median_unfiltered_cpu_seconds": median(times[False]),
        "median_filtered_cpu_seconds": median(times[True]),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be positive")
    print(json.dumps(benchmark(args.repeats), indent=2))
