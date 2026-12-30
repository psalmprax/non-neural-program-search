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


def check_replay(saved, fresh, report, expected_work, expected_survivors):
    """Only timings are host-specific. Never infer a score tie from changed work."""
    check(len(saved) == len(fresh), "fresh count")
    for old, new in zip(saved, fresh, strict=True):
        label = f"fresh task {old['seed']}"
        for field in ("seed", "split", "digest", "verdict", "survivors"):
            check(old[field] == new[field], f"{label} {field}")
        check(old["arms"].keys() == new["arms"].keys(), f"{label} arms")
        for arm, before in old["arms"].items():
            after = new["arms"][arm]
            check(before["checks"] == after["checks"], f"{label} {arm} work drift")
            check(tuple(before["prefix"]) == tuple(after["prefix"]), f"{label} {arm} order drift: expected {before['prefix']!r}, actual {after['prefix']!r}")
    check(report["result_sha256"] == expected_work, "fresh work digest")
    check(report["survivors_sha256"] == expected_survivors, "fresh survivor identities")


def audit(replay=False, plan=None, strict_blas=True):
    """Exact replay is unconditional. Keep strict_blas for existing callers."""
    rows = [json.loads(s) for s in gzip.decompress((ROOT/"screens.jsonl.gz").read_bytes()).splitlines()]
    check(len(rows) == 432, "record count")
    if replay:
        identities = json.loads((ROOT/"survivor_sets.json").read_text())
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
            check_replay(chunk, fresh_rows, fresh_rep, digest, identities[str(seed)])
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
    print("verified", len(rows), "rows, replay", replay, "GTC", plan)



if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", action="store_true")
    parser.add_argument("--gtc")
    parser.add_argument("--strict-blas", action="store_true", help="retained for compatibility, replay is always strict")
    args = parser.parse_args()
    audit(args.replay, args.gtc, strict_blas=args.strict_blas)
