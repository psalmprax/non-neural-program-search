# Part of the check of commit 28761d7 (docs/check_28761d7.md). It ran against that commit; later commits change some of the
# interfaces it calls. Outputs: results/check_28761d7/ (set NNPS_CHECK_OUT to write elsewhere).
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
REPO = _os.path.normpath(_os.path.join(_HERE, "..", ".."))
SRC = _os.path.join(REPO, "src")
WORK = _os.environ.get("NNPS_CHECK_OUT", _os.path.join(REPO, "results", "check_28761d7"))
import json, sys
R = REPO + "/results/"
for name in ("realistic", "dates"):
    a = json.load(open(R + f"bench_hybrid31_{name}.json")); b = json.load(open(WORK + f"/bench_{name}.json"))
    print(f"== {name}: committed vs re-run here (percent of tasks fully right)")
    for k in ("leg_right", "fix_right", "ast_ranker_right", "active_1c_right", "active_2c_right", "oracle_k_right"):
        print(f"   {k:18s} {a['summary']['overall'][k]:6.1f}  {b['summary']['overall'][k]:6.1f}")
    print("   mean cpu s        ", a["summary"]["mean_cpu_s"], b["summary"]["mean_cpu_s"], "| wall", a["summary"]["wall_seconds"], b["summary"]["wall_seconds"])
    print("   diffs (committed):", a["summary"]["diffs_pp_95ci"])
    print("   diffs (here):     ", b["summary"]["diffs_pp_95ci"])
    ra = {r["name"]: r for r in a["rows"]}; rb = {r["name"]: r for r in b["rows"]}
    for k in ("leg_right", "fix_right", "ast_right", "active_1c_right", "active_2c_right", "oracle_k"):
        ch = [n for n in ra if ra[n][k] != rb[n][k]]
        print(f"   tasks whose {k} differs between the two runs: {len(ch)}", ch[:6])
    print("   same program chosen by the ranker:", sum(ra[n].get("ast_program") == rb[n].get("ast_program") for n in ra), "of", len(ra))
