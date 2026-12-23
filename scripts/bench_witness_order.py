"""Post-hoc binary diagnostic. Compare fixed, learned and optimal order on fresh seeds."""
import json
from statistics import median
import time

from bench_witness_search import task, train
from scientia_x.witness_order import BinaryIndex
from scientia_x.witness_search import search, verify


def run():
    base_seed = 15532026
    models, training = train(base_seed)
    start = time.perf_counter_ns()
    index = BinaryIndex(("a", "b", "c"))
    build = time.perf_counter_ns()-start
    rows = []
    arms = ("input", "magnitude", "predict_ucb", "optimal")
    for i in range(144):
        p, _ = task(base_seed+30000+i, "binary")
        results = {}
        truth = None
        for arm in arms[i%4:]+arms[:i%4]:
            start = time.perf_counter_ns()
            if arm == "optimal":
                dp = index.solve(p)
                receipt = dp.receipt
            else:
                r = search(p, policy="predict" if arm == "predict_ucb" else arm,
                           memory=models["ucb"], plan="cpu-O3", fuse=True)
                receipt = r.receipt
            middle = time.perf_counter_ns()
            survivors = verify(p, receipt)
            end = time.perf_counter_ns()
            if truth is None:
                truth = survivors
            if survivors != truth:
                raise ArithmeticError("different survivor sets")
            results[arm] = {"checks": receipt.checks, "plan_and_search_ns": middle-start,
                            "with_replay_ns": end-start}
        if min(x["checks"] for x in results.values()) != results["optimal"]["checks"]:
            raise ArithmeticError("a policy beat the reference")
        rows.append({"digest": receipt.problem_digest, "arms": results,
                     "states": dp.states, "transitions": dp.transitions})
    summary = {}
    for a in arms:
        runs = [r["arms"][a] for r in rows]
        summary[a] = {"checks": sum(r["checks"] for r in runs),
                      "matches_optimum": sum(r["arms"][a]["checks"] == r["arms"]["optimal"]["checks"]
                                             for r in rows),
                      "median_search_us": median(r["plan_and_search_ns"] for r in runs)/1e3,
                      "median_with_replay_us": median(r["with_replay_ns"] for r in runs)/1e3}
    return {"seed": base_seed, "training": training, "index_build_ns": build,
            "index_checks": index.build_checks, "summary": summary, "rows": rows}


if __name__ == "__main__":
    print(json.dumps(run(), separators=(",", ":")))
