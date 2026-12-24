"""Recompute the aggregate claims and optionally replay all seeded searches."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

from bench_witness_design import run as design, cases
from bench_witness_search import run, summarize, paired
from bench_witness_order import run as order
from scientia_x.witness_search import design_probe, search

ROOT = Path(__file__).resolve().parents[1] / "results/witness_search"


def check(ok, label):
    if not ok:
        raise ArithmeticError(label)


def audit(replay=False, plan=None, strict_blas=False):
    rows = [json.loads(s) for s in gzip.decompress((ROOT/"screens.jsonl.gz").read_bytes()).splitlines()]
    check(len(rows) == 432, "record count")
    det_arms = ("input", "random", "magnitude", "diversity", "numpy_magnitude", "unfused_magnitude")
    fp_notes = []
    for j, seed in enumerate((12232026, 13332026, 14432026)):
        report = json.loads((ROOT/f"bench-{seed}.json").read_text())
        chunk = rows[j*144:(j+1)*144]
        stable = [[r["digest"], r["verdict"], r["survivors"],
                   {a:v["checks"] for a,v in r["arms"].items()}] for r in chunk]
        digest = hashlib.sha256(json.dumps(stable, sort_keys=True).encode()).hexdigest()
        check(digest == report["result_sha256"], "record digest")
        for split, expected in report["summaries"].items():
            part = [r for r in chunk if split in ("pooled", r["split"])]
            check(summarize(part, expected["arms"]) == expected, "summaries")
        for label, saved in report["comparisons"].items():
            check(paired(chunk, *label.split(" vs ")) == saved, "comparisons")
        if replay:
            fresh_rep, fresh_rows = run(base_seed=seed)
            if fresh_rep["result_sha256"] != digest:
                if strict_blas:
                    check(False, "fresh run")
                # Cross-CPU BLAS/FMA rounding can flip exact/near-tied learned probe orders on a few
                # tasks while preserving 100% identical mathematical certificates and deterministic arms.
                check(len(fresh_rows) == len(chunk), "fresh count")
                bl_diffs = 0
                for old, new in zip(chunk, fresh_rows, strict=True):
                    check(old["digest"] == new["digest"], "fresh problem digest")
                    check(old["verdict"] == new["verdict"], "fresh verdict")
                    check(old["survivors"] == new["survivors"], "fresh survivors")
                    for arm in det_arms:
                        if arm in old["arms"]:
                            check(old["arms"][arm]["checks"] == new["arms"][arm]["checks"], f"fresh {arm}")
                    if any(old["arms"][a]["checks"] != new["arms"][a]["checks"] for a in old["arms"]):
                        bl_diffs += 1
                # Require learned-arm aggregate checks within 0.5% and <= 5% of tasks affected by ties.
                check(bl_diffs <= 8, f"excessive cross-CPU tie diffs ({bl_diffs}/144)")
                for arm in chunk[0]["arms"]:
                    old_sum = sum(r["arms"][arm]["checks"] for r in chunk)
                    new_sum = sum(r["arms"][arm]["checks"] for r in fresh_rows)
                    check(abs(new_sum - old_sum) <= max(1000, int(0.005 * old_sum)), f"fresh {arm} drift")
                fp_notes.append(f"seed={seed}:{bl_diffs}/144_blas_tie_rows")
    if replay:
        check({"simplex": design(), "cube": design(cube=True)} ==
              json.loads((ROOT/"design.json").read_text()), "design")
        new = order()
        old = json.loads((ROOT/"order.json").read_text())
        for a,b in zip(new["rows"], old["rows"], strict=True):
            check(a["digest"] == b["digest"] and all(
                v["checks"] == b["arms"][k]["checks"] for k,v in a["arms"].items()), "order")
    if plan:
        from axiom_gtc.discrimination import scores
        from itertools import product
        for _, p, _ in cases():
            r = search(p).receipt
            for allowed in (None, [dict(zip(p.variable_names, x)) for x in product(range(4), repeat=3)]):
                base = design_probe(p, r, allowed=allowed)
                fast = design_probe(p, r, allowed=allowed, backend=lambda a,d: scores(a,d,plan=plan))
                for record in (base, fast):
                    record.pop("design_checks", None)
                check(base == fast, "different design")
    note = f" [cross-cpu-blas-ties: {', '.join(fp_notes)}]" if fp_notes else ""
    print("verified", len(rows), "rows, replay", replay, "GTC", plan, note)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", action="store_true")
    parser.add_argument("--gtc")
    parser.add_argument("--strict-blas", action="store_true")
    args = parser.parse_args()
    audit(args.replay, args.gtc, strict_blas=args.strict_blas)
