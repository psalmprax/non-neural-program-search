"""Differential regression: the same tasks through an old and a new copy of the engine, with a cap on executions
(not on time), so both runs are deterministic.  argv: <src dir> <out json> [max_exec]"""
# Part of the check of commit 28761d7 (docs/check_28761d7.md). It ran against that commit; later commits change some of the
# interfaces it calls. Outputs: results/check_28761d7/ (set NNPS_CHECK_OUT to write elsewhere).
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
REPO = _os.path.normpath(_os.path.join(_HERE, "..", ".."))
SRC = _os.path.join(REPO, "src")
WORK = _os.environ.get("NNPS_CHECK_OUT", _os.path.join(REPO, "results", "check_28761d7"))
import json, os, sys
SRC, OUT = sys.argv[1], sys.argv[2]
MAXE = int(sys.argv[3]) if len(sys.argv) > 3 else 200000
sys.path.insert(0, SRC)
import bustle, run30, sx, views, explore31

E = sx.Engine()
E.lib.sx_set_max_values(20_000_000)
E.lib.sx_set_max_bytes(3_000_000_000)
rows = []
for name in ("bustle", "dates", "prose"):
    for t in explore31.tasks(name):
        ins, outs, test_in = t["train_in"], t["train_out"], t["test_in"]
        if not outs or not all(isinstance(o, str) for o in outs) or not all(isinstance(x, str) for e in ins + test_in for x in e):
            continue
        c = bustle.constants(ins, outs)
        nin = len(ins[0])
        for cfg in ("plain", "etl"):
            E.set_leaf_weights(None)
            E.set_split(cfg == "etl")
            E.set_patience(2 if cfg == "etl" else 0)
            I = ins
            nv = 0
            if cfg == "etl":
                cols, vnames = views.views(ins + test_in, len(ins), outs)
                ext = [row + [col[i] for col in cols] for i, row in enumerate(ins + test_in)]
                I = ext[:len(ins)]
                nv = len(cols)
                E.set_leaf_weights([1] * len(c) + [1] * nin + [2] * len(cols))
            r = E.search(I, outs, c, time_limit=0.0, max_exec=MAXE, maxb=64, zref=-3.0)
            rows.append({"set": name, "task": t["name"], "cfg": cfg, "views": nv, "found": bool(r["found"]),
                         "prog": repr(r["prog"]), "weight": r["weight"], "pieces": r["pieces"], "exec": r["exec"],
                         "values": r["values"], "bucket": r["bucket"], "cap": r["cap"],
                         "history": [(w, repr(p)) for _, w, p in r["history"]]})
E.set_leaf_weights(None); E.set_split(False); E.set_patience(0)
json.dump(rows, open(OUT, "w"))
print(SRC, len(rows), "searches,", sum(r["found"] for r in rows), "found")
