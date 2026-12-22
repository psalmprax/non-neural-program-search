"""UMSD-SKEL-MINER-001: the registered Phase 0 run (docs/prereg_umsd_skeleton_miner_001.md and its amendment 1).

Mines five pools with the Phase 0 miner (src/skeleton_mine.py) into one hash-chained store, and computes the five
registered outcomes, the stop rules and the unmarked report:

  main     the 48 drawn fixtures and the 9 planted systems       O2, clusters, quarantines, transfers
  drawn    the 48 drawn fixtures alone                           O5 (fixture rate), clusters among drawn fixtures
  null     the registered null model, 10 per drawn fixture       O5 (null rate)
  shuffle  the 10 control bases and their kind-shuffled twins    O3
  shifted  the 10 originals and their degree-shifted twins       O4

O1 (bit-stability) is read from the two files that hold it: the JUnit report of src/test_skeleton_canon.py run with
the Rust build required (T-BS1 to T-BS10 on every drawn, planted and control system), and the report of the full
differential fuzz (scripts/umsd_skeleton/differential_fuzz.py at scale 1.0).

    PYTHONPATH=src python3 scripts/umsd_skeleton/run_001.py --out <dir> --junit <tbs.xml> --fuzz <fuzz_report.json>
"""
import argparse
import hashlib
import json
import os
import platform
import re
import sys
import time
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
import skeleton_canon as K  # noqa: E402
import skeleton_mine as M  # noqa: E402
from skeleton_store import SkeletonStore, verify  # noqa: E402

FIXTURES = os.path.join(ROOT, "src", "fixtures", "umsd_skeleton_fixtures_001.json")
FIXTURES_SHA256 = "6666e997197b281f7089f08d6adfd84482ff766105251aa1e8f2fef23a8177ed"   # amendment 1
FUZZ_COUNTS = {"A": 400_000, "B": 200_000, "C": 200_000, "D": 200_000, "E": 2_000}
TBS_IDS = [f"T-BS{i}" for i in range(1, 11)]
EARLY = ("PARSE", "BUDGET_N", "BUDGET_TIME", "BUDGET_PH")
TRIPLES = {"PL-SIR": ["PL-SIR-1", "PL-SIR-2", "PL-SIR-3"], "PL-SN": ["PL-SN-1", "PL-SN-2", "PL-SN-3"],
           "PL-PH": ["PL-PH-1", "PL-PH-2", "PL-PH-3"]}


def sha256_file(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def frac(x):
    return {"value": str(x), "float": round(float(x), 6)}


# ---------------------------------------------------------------------------------------------------------- O1
def bit_stability(junit_path, fuzz_path):
    cases = defaultdict(Counter)
    for tc in ET.parse(junit_path).getroot().iter("testcase"):
        m = re.match(r"test_tbs(\d+)_", tc.get("name", ""))
        if not m:
            continue
        outcome = "passed"
        for child in tc:
            if child.tag in ("failure", "error"):
                outcome = "failed"
            elif child.tag == "skipped":
                outcome = "skipped"
        cases[f"T-BS{m.group(1)}"][outcome] += 1
    fuzz = json.load(open(fuzz_path))
    counts = fuzz.get("counts", {})
    fuzz_ok = (fuzz.get("scale") == 1.0 and fuzz.get("total_divergences") == 0
               and all(counts.get(c, {}).get("cases") == n and counts[c]["agree"] == n for c, n in FUZZ_COUNTS.items()))
    per_test = {}
    for t in TBS_IDS:
        c = cases.get(t, Counter())
        per_test[t] = {"passed": c["passed"], "failed": c["failed"], "skipped": c["skipped"],
                       "all_passed": c["passed"] > 0 and c["failed"] == 0 and c["skipped"] == 0}
    per_test["T-BS4"]["differential_fuzz"] = {
        "scale": fuzz.get("scale"), "cases": {c: counts.get(c, {}).get("cases") for c in FUZZ_COUNTS},
        "agree": {c: counts.get(c, {}).get("agree") for c in FUZZ_COUNTS}, "set_G": counts.get("G"),
        "total_divergences": fuzz.get("total_divergences"), "rust_commit": fuzz.get("rust_commit"),
        "harness_sha256": fuzz.get("harness_sha256"), "reference_sha256": fuzz.get("reference_sha256"),
        "passed": fuzz_ok}
    per_test["T-BS4"]["all_passed"] = per_test["T-BS4"]["all_passed"] and fuzz_ok
    return {"per_test": per_test, "passes": all(per_test[t]["all_passed"] for t in TBS_IDS)}


# ------------------------------------------------------------------------------------------------ outcomes
def by_id(result):
    return {s["id"]: s for s in result["systems"]}


def cluster_of(result, rid):
    for c in result["clusters"]:
        if rid in c.get("members", []):
            return c
    return None


def planted_recovery(main):
    systems, out = by_id(main), {}
    for name, ids in TRIPLES.items():
        statuses = {i: systems[i]["status"] for i in ids}
        cl = [cluster_of(main, i) for i in ids]
        one = all(c is not None for c in cl) and len({c["canonical"] for c in cl}) == 1
        c = cl[0] if one else None
        ok = (all(v == "OK" for v in statuses.values()) and one and c["diversity"] >= 3 and c["support"] >= 2
              and c["status"] == "LIFTED")
        out[name] = {"member_status": statuses, "one_cluster": one,
                     "cluster": None if c is None else {k: c.get(k) for k in
                                                        ("members", "fields", "diversity", "support", "status",
                                                         "lift", "rank", "digest")},
                     "recovered": ok}
    n = sum(v["recovered"] for v in out.values())
    return {"triples": out, "recovered": n, "passes": n == 3}


def kind_shuffle(shuffle, doc):
    systems = by_id(shuffle)
    rows, passing = [], 0
    for tw in doc["kind_shuffled"]:
        t, b = systems[tw["id"]], systems[tw["twin_of"]]
        env_pass = t.get("envelope") == "PASS"
        passing += env_pass
        c = cluster_of(shuffle, tw["id"])
        rows.append({"twin": tw["id"], "base": tw["twin_of"], "twin_envelope": t.get("envelope"),
                     "twin_status": t["status"], "base_envelope": b.get("envelope"), "base_status": b["status"],
                     "clustered_with_base": bool(c and tw["twin_of"] in c["members"])})
    return {"pairs": rows, "twins_passing_envelope": passing, "of": len(rows), "passes": passing <= 1}


def degree_shift(shifted, doc):
    systems = by_id(shifted)
    rows, shared = [], 0
    for tw in doc["degree_shifted"]:
        t, o = systems[tw["id"]], systems[tw["twin_of"]]
        c = cluster_of(shifted, tw["id"])
        same_cluster = bool(c and tw["twin_of"] in c["members"])
        shared += same_cluster
        rows.append({"twin": tw["id"], "original": tw["twin_of"], "twin_status": t["status"],
                     "original_status": o["status"], "same_canonical_form": t.get("canonical") == o.get("canonical")
                     and t.get("canonical") is not None, "share_a_cluster": same_cluster})
    return {"pairs": rows, "pairs_sharing_a_cluster": shared, "of": len(rows), "passes": shared <= 1}


def sharing_rate(result):
    """Share of systems whose canonical form equals another system's in the same pool (registered O5 measure;
    systems without a canonical form, quarantined before canonicalization, count in the denominator only)."""
    forms = Counter(s["canonical"] for s in result["systems"] if s.get("canonical"))
    sharing = [s["id"] for s in result["systems"] if s.get("canonical") and forms[s["canonical"]] >= 2]
    return Fraction(len(sharing), len(result["systems"])), sharing


def null_margin(drawn, null):
    fr, fixture_ids = sharing_rate(drawn)
    nr, null_ids = sharing_rate(null)
    groups = defaultdict(list)
    for s in drawn["systems"]:
        if s["id"] in fixture_ids:
            groups[s["canonical"]].append(s["id"])
    return {"fixture_rate": frac(fr), "fixtures": len(drawn["systems"]), "fixtures_sharing": len(fixture_ids),
            "fixture_groups": sorted(groups.values()),
            "null_rate": frac(nr), "null_systems": len(null["systems"]), "null_sharing": len(null_ids),
            "ratio_needed": "fixture rate >= 2 x null rate and >= null rate + 0.05",
            "passes": fr >= 2 * nr and fr >= nr + Fraction(1, 20),
            "stop": fr < Fraction(3, 2) * nr or fr < nr + Fraction(1, 40)}


# ------------------------------------------------------------------------------------------------ report
def per_stratum(main, doc):
    recs = {r["id"]: r for r in doc["drawn"] + doc["planted"]}
    out = {}
    for s in main["systems"]:
        st = out.setdefault(s["stratum"], {"systems": 0, "status": Counter(), "heterogeneous_dimensions": 0,
                                           "kinds": Counter(), "envelope": Counter()})
        st["systems"] += 1
        st["status"][s["status"]] += 1
        st["kinds"][s["kind"]] += 1
        st["envelope"][s.get("envelope", "not reached")] += 1
        dims = recs[s["id"]].get("dims") or []
        st["heterogeneous_dimensions"] += len({tuple(d) for d in dims}) >= 2
    return {k: {kk: (dict(vv) if isinstance(vv, Counter) else vv) for kk, vv in v.items()} for k, v in out.items()}


def clusters_view(result):
    return [{k: c.get(k) for k in ("members", "kind", "fields", "diversity", "support", "nodes", "status", "lift",
                                   "rank", "digest")} for c in result["clusters"] if "members" in c]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--junit", required=True)
    ap.add_argument("--fuzz", required=True)
    ap.add_argument("--fixtures", default=FIXTURES, help="development only; the registered run uses the default")
    ap.add_argument("--development", action="store_true",
                    help="allow a fixture file other than the registered one; the report is marked development")
    args = ap.parse_args()
    t0 = time.time()
    os.makedirs(args.out, exist_ok=True)
    fixtures_sha = sha256_file(args.fixtures)
    if fixtures_sha != FIXTURES_SHA256 and not args.development:
        raise SystemExit(f"fixture file {fixtures_sha} is not the registered {FIXTURES_SHA256}")
    doc = json.load(open(args.fixtures))
    store_path = os.path.join(args.out, "store.jsonl")
    if os.path.exists(store_path):
        raise SystemExit(f"{store_path} exists: the store is append-only and a run starts a new one")
    store = SkeletonStore(store_path)
    store.append({"event": "run", "study": "UMSD-SKEL-MINER-001", "fixtures_sha256": fixtures_sha,
                  "miner_sha256": sha256_file(M.__file__), "canon_sha256": sha256_file(K.__file__),
                  "run_script_sha256": sha256_file(os.path.abspath(__file__))})

    nulls = M.null_model(doc["drawn"])
    with open(os.path.join(args.out, "null_systems.json"), "w") as f:
        json.dump(nulls, f, indent=0)
    originals = {r["id"]: r for r in doc["drawn"] + doc["planted"] + doc["control_bases"]}
    pools = {
        "main": doc["drawn"] + doc["planted"],
        "drawn": doc["drawn"],
        "null": nulls,
        "shuffle": doc["control_bases"] + doc["kind_shuffled"],
        "shifted": [originals[t["twin_of"]] for t in doc["degree_shifted"]] + doc["degree_shifted"],
    }
    mined, seconds = {}, {}
    for name, recs in pools.items():
        t1 = time.time()
        mined[name] = M.mine(recs, store, pool=name)
        seconds[name] = round(time.time() - t1, 2)
    store.append({"event": "end"})
    verify(store_path)

    o1 = bit_stability(args.junit, args.fuzz)
    o2 = planted_recovery(mined["main"])
    o3 = kind_shuffle(mined["shuffle"], doc)
    o4 = degree_shift(mined["shifted"], doc)
    o5 = null_margin(mined["drawn"], mined["null"])
    early = sum(1 for s in mined["drawn"]["systems"] if s["status"] in EARLY)
    n_drawn = len(doc["drawn"])
    stops = {"quarantined_before_canonicalization": {"count": early, "of": n_drawn,
                                                     "stop": Fraction(early, n_drawn) > Fraction(1, 4)},
             "bit_stability_below_100": {"stop": not o1["passes"]},
             "null_margin": {"stop": o5["stop"]}}
    lifted = [c for c in mined["main"]["clusters"] if c.get("status") == "LIFTED"]
    report = {
        "study": "UMSD-SKEL-MINER-001", "development": bool(args.development),
        "registration": "docs/prereg_umsd_skeleton_miner_001.md (+ amendment 1)",
        "fixtures_sha256": fixtures_sha,
        "code_sha256": {"skeleton_canon.py": sha256_file(K.__file__), "skeleton_mine.py": sha256_file(M.__file__),
                        "run_001.py": sha256_file(os.path.abspath(__file__))},
        "python": platform.python_version(),
        "outcomes": {"O1_bit_stability": o1, "O2_planted_recovery": o2, "O3_kind_shuffled": o3,
                     "O4_degree_shifted": o4, "O5_null_margin": o5},
        "stop_rules": stops, "stopped": any(v["stop"] for v in stops.values()),
        "report": {
            "per_stratum_main_pool": per_stratum(mined["main"], doc),
            "clusters_among_drawn_fixtures": clusters_view(mined["drawn"]),
            "clusters_main_pool": clusters_view(mined["main"]),
            "declared_results_transferred": {
                "clusters": [{"members": c["members"], "transfers_checked": c["lift"]["transfers_checked"]}
                             for c in lifted],
                "total": sum(c["lift"]["transfers_checked"] for c in lifted)},
            "digest_collisions": [c for name in mined for c in mined[name]["clusters"] if c.get("status") == "COLLISION"],
            "removed_polyhedron_rows": {s["id"]: s["removed_rows"] for name in ("main", "null")
                                        for s in mined[name]["systems"] if s.get("removed_rows")},
            "null_systems": {"count": len(nulls), "by_kind": dict(Counter(r["kind"] for r in nulls))},
            "seconds_per_pool": seconds,
            "wall_seconds": round(time.time() - t0, 2),
        },
        "systems": {name: mined[name]["systems"] for name in mined},
    }
    with open(os.path.join(args.out, "run.json"), "w") as f:
        json.dump(report, f, indent=1, default=str)
    summary = {"O1": o1["passes"], "O2": f"{o2['recovered']} of 3", "O3": f"{o3['twins_passing_envelope']} of 10",
               "O4": f"{o4['pairs_sharing_a_cluster']} of 10",
               "O5": {"fixture_rate": o5["fixture_rate"]["value"], "null_rate": o5["null_rate"]["value"],
                      "passes": o5["passes"]},
               "stopped": report["stopped"], "wall_seconds": report["report"]["wall_seconds"]}
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
