"""PROSE: the study 31 engine with the clicked rows as extra examples (the control for the commit's click arms).
Only tasks where the click arm asked about a row are searched again; for the others the registered study 31 run stands.
Row numbers and pass/fail only; no task text is written.  argv: <arms, e.g. same1,random1> [time limit]"""
# Part of the check of commit 28761d7 (docs/check_28761d7.md). It ran against that commit; later commits change some of the
# interfaces it calls. Outputs: results/check_28761d7/ (set NNPS_CHECK_OUT to write elsewhere).
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
REPO = _os.path.normpath(_os.path.join(_HERE, "..", ".."))
SRC = _os.path.join(REPO, "src")
WORK = _os.environ.get("NNPS_CHECK_OUT", _os.path.join(REPO, "results", "check_28761d7"))
import hashlib, json, os, random, sys
sys.path.insert(0, SRC)
import prose31, validate_prose31 as VP
from nnps.strings import synthesize_strings

ARMS = sys.argv[1].split(",")
T = float(sys.argv[2]) if len(sys.argv) > 2 else 10.0
OUT = WORK + "/prose_controls.json"
Q = json.load(open(WORK + "/prose_queried.json"))
res = json.load(open(OUT)) if os.path.exists(OUT) else {}
tasks = [t for t in prose31.load() if t["test_out"]]
KEY = lambda t: hashlib.sha256(json.dumps([t["train_in"], t["train_out"]]).encode()).hexdigest()
count = {}
for t in tasks:
    count[KEY(t)] = count.get(KEY(t), 0) + 1
for ti, t in enumerate(tasks):
    key = KEY(t)
    q = Q.get(key, {})
    row = res.setdefault(t["name"], {})
    for arm in ARMS:
        if arm in row:
            continue
        if count[key] > 1:                                # two tasks share their three examples: the note of rows is not per task
            row[arm] = "shared key"
            continue
        asked = q.get(arm[-1], [])
        if arm == "same2" and asked == q.get("1", []) and isinstance(row.get("same1"), dict):
            row[arm] = row["same1"]                       # the second click was not used: the same search as same1
            continue
        if not asked:
            row[arm] = None                               # no click on this task
            continue
        idx = asked if arm.startswith("same") else random.Random(9000 + ti).sample(range(len(t["test_in"])), len(asked))
        ex = list(zip(t["train_in"], t["train_out"])) + [(t["test_in"][j], t["test_out"][j]) for j in idx]
        r = synthesize_strings(ex, time_limit=T, split=True, patience=2, use_views=True, full_column_views=False, top_k=1, unify=False)
        if r is None:
            row[arm] = {"fits": False, "right": False, "right_unqueried": False if len(t["test_out"]) > len(set(idx)) else None, "idx": idx, "t": T}
        else:
            outs = []
            for x in t["test_in"]:
                try:
                    outs.append(r["run"](x))
                except Exception:
                    outs.append(None)
            ev = VP._eval_outputs(outs, t["test_out"], exclude_indices=idx)
            row[arm] = {"fits": True, "right": ev["right"], "right_unqueried": ev["right_unqueried"], "idx": idx, "cpu": round(r["cpu"], 3), "t": T}
        json.dump(res, open(OUT + ".tmp", "w")); os.replace(OUT + ".tmp", OUT)
        print(ti, t["name"], arm, row[arm]["right_unqueried"], flush=True)
json.dump(res, open(OUT, "w"))
print("done", ARMS, sum(1 for v in res.values() for a in ARMS if isinstance(v.get(a), dict)), "results;", sum(v.get(ARMS[0]) == "shared key" for v in res.values()), "tasks left out for a shared key")
