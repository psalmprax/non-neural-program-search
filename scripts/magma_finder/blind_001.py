"""MAGMA-FINDER-001: rediscover five known hard finite models without being told a size (docs/prereg_magma_finder_001_draft.md).

    python3 scripts/magma_finder/blind_001.py --out <dir> --etp <etp data dir> [--rehearse]

Refuses to open the sealed laws until docs/prereg_magma_finder_001.json exists and lists the hashes of the files as they are.
--rehearse runs the same code on five development laws. LEAN names the Lean 4.19.0 binary. One law at a time per process; a finished
law is not run again.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from multiprocessing import Pool

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
import etp_laws as E  # noqa: E402
import magma_finder as M  # noqa: E402
import magma_sealed as S  # noqa: E402

SETTINGS = {"max_size": 40, "sat_sizes": 8, "sat_steps": 50_000_000, "rounds": (100_000, 3_000_000, 100_000_000, 1_000_000_000)}
REHEARSAL = {"R1": 14870, "R2": 10211, "R3": 6100, "R4": 7178, "R5": 6224}      # three with a model found in development, two without
FILES = ("scripts/magma_finder/blind_001.py", "src/magma_finder.py", "src/magma_sealed.py", "src/etp_laws.py",
         "src/symsearch/symsearch.c", "src/symsearch/Makefile")


def hashes() -> dict:
    return {f: E.sha256_file(os.path.join(ROOT, f)) for f in FILES}


def one(job):
    name, number, text, settings, lean = job
    f, t = E.parse_law(text), time.time()
    r = M.find([f], None, **settings)
    out = {"name": name, "law": number, "found": None, "tried": r["tried"], "search_seconds": round(time.time() - t, 1)}
    if r["found"]:
        x = r["found"]
        t = time.time()
        ok, said = M.certify([f], None, x["table"], x["n"], lean)
        out |= {"found": x, "certified": ok, "certification": said, "lean_seconds": round(time.time() - t, 1)}
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--etp", required=True)
    ap.add_argument("--rehearse", action="store_true")
    args = ap.parse_args()
    lean = os.environ.get("LEAN")
    if not lean:
        raise SystemExit("set LEAN to the Lean 4.19.0 binary")
    if not args.rehearse:
        reg = os.path.join(ROOT, "docs", "prereg_magma_finder_001.json")
        if not os.path.exists(reg) or json.load(open(reg))["code_sha256"] != hashes():
            raise SystemExit("not registered, or the code changed since: the sealed laws stay closed")
    lines, laws = S.load_laws5(os.path.join(args.etp, "eq_size5.txt")), REHEARSAL if args.rehearse else S.TESTED
    os.makedirs(args.out, exist_ok=True)
    path = os.path.join(args.out, "rows.jsonl")
    done = {json.loads(x)["name"] for x in open(path)} if os.path.exists(path) else set()
    jobs = [(k, i, lines[i - 1], SETTINGS, lean) for k, i in laws.items() if k not in done]
    with Pool(2) as pool:
        for r in pool.imap_unordered(one, jobs):
            with open(path, "a") as f:
                f.write(json.dumps(r) + "\n")
            print(r["name"], r["law"], r["found"] and r["found"]["n"], r.get("certified"), r["search_seconds"], flush=True)
    rows = {r["name"]: r for r in map(json.loads, open(path))}
    good = sorted(k for k, r in rows.items() if r["found"] and r["certified"])
    print(json.dumps({"rehearsal": args.rehearse, "certified": good, "of": len(laws), "passes": len(good) == len(laws),
                      "code_sha256": hashlib.sha256(json.dumps(hashes(), sort_keys=True).encode()).hexdigest()}))


if __name__ == "__main__":
    main()
