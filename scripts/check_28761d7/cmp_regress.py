# Part of the check of commit 28761d7 (docs/check_28761d7.md). It ran against that commit; later commits change some of the
# interfaces it calls. Outputs: results/check_28761d7/ (set NNPS_CHECK_OUT to write elsewhere).
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
REPO = _os.path.normpath(_os.path.join(_HERE, "..", ".."))
SRC = _os.path.join(REPO, "src")
WORK = _os.environ.get("NNPS_CHECK_OUT", _os.path.join(REPO, "results", "check_28761d7"))
import json, sys
a, b = json.load(open(sys.argv[1])), json.load(open(sys.argv[2]))
assert len(a) == len(b), (len(a), len(b))
keys = ["set", "task", "cfg", "views", "found", "prog", "weight", "pieces", "exec", "values", "bucket", "cap", "history"]
diff = [(x, y) for x, y in zip(a, b) if any(x[k] != y[k] for k in keys)]
print(f"{len(a)} searches compared on {len(keys)} fields; {len(diff)} differ")
by = {}
for x in a: by.setdefault((x["set"], x["cfg"]), []).append(x["found"])
print("found per set/config (old):", {f"{k[0]}/{k[1]}": f"{sum(v)}/{len(v)}" for k, v in by.items()})
for x, y in diff[:8]:
    print(" DIFF", x["set"], x["cfg"], [k for k in keys if x[k] != y[k]], "| exec", x["exec"], y["exec"], "| values", x["values"], y["values"], "| found", x["found"], y["found"], "| weight", x["weight"], y["weight"])
