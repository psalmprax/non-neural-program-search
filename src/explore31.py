"""Development for study 31 (seed 100 only for synthetic tasks; BUSTLE's 38 and SyGuS's 89 are development data after
study 30). Configurations of the string search: splitting the output into pieces, inputs without outputs (the test
inputs, as a spreadsheet column gives them), output-shape penalties, patience. Each run keeps the held program's
history, so the answer at every budget comes from one run.

    python3 explore31.py <config> <set> [t=10]     -> results/dev31/<config>_<set>.json
    python3 explore31.py table                      -> a table of every stored run

Sets: dev (60 synthetic, 4 training and 6 test examples), bustle (its own training and test examples), sygus (the
first 3 examples are training and the rest test, for tasks with at least 4; the packaged test examples repeat the
training ones).
"""
import glob
import json
import os
import sys

import bustle
import run30
import sx

RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results", "dev31")
BUDGETS = [0.1, 0.3, 1.0, 3.0, 10.0, 30.0]
CONFIGS = {
    "plain": {},
    "split": {"split": 1},
    "split_unl": {"split": 1, "unl": 1},
    "split_unl_p3": {"split": 1, "unl": 1, "pen": 3, "ppen": 3},
    "split_unl_p6": {"split": 1, "unl": 1, "pen": 6, "ppen": 6},
    "split_unl_p10": {"split": 1, "unl": 1, "pen": 10, "ppen": 10},
    "split_unl_p6_pat2": {"split": 1, "unl": 1, "pen": 6, "ppen": 6, "pat": 2},
    "split_unl_p6_pat3": {"split": 1, "unl": 1, "pen": 6, "ppen": 6, "pat": 3},
    "scored_split_unl_p6": {"split": 1, "unl": 1, "pen": 6, "ppen": 6, "model": 1},
    "split_pat2": {"split": 1, "pat": 2},
    "scored_split": {"split": 1, "model": 1},
    "split_unl5": {"split": 1, "unl": 1, "unl_max": 5},
    "views_split": {"split": 1, "views": 2},
    "views_scored_split": {"split": 1, "views": 2, "model": 1},
    "views_split_unl_p6": {"split": 1, "unl": 1, "pen": 6, "ppen": 6, "views": 2},
    "etl": {"split": 1, "views": 2, "pat": 2},
    "views3_split_unl_p6": {"split": 1, "unl": 1, "pen": 6, "ppen": 6, "views": 3},
}


def tasks(name):
    out = []
    if name == "prose":                                  # study 31's test set (prose31.py)
        import prose31
        return prose31.load()
    src = json.load(open(os.path.join(run30.CACHE, "tasks31_dates.json"))) if name == "dates" else run30.load_set(name)
    for i, t in enumerate(src):
        t = dict(t)
        t.setdefault("name", str(i))
        if name == "sygus":
            ins, outs = t["train_in"], t["train_out"]
            if len(outs) >= 4:
                t["train_in"], t["train_out"], t["test_in"], t["test_out"] = ins[:3], outs[:3], ins[3:], outs[3:]
            else:
                t["test_in"], t["test_out"] = [], []
        out.append(t)
    return out


def share(tree, ins, outs):
    """the share of held-out examples the program gets right"""
    ok = 0
    for row, o in zip(ins, outs):
        try:
            ok += run30.ev(tree, row, filt=False) == o
        except Exception:
            pass
    return round(ok / len(outs), 4)


def answer_at(row, b):
    """the program an anytime search returns at budget b"""
    if row.get("final") and row["final"]["t"] <= b:
        return row["final"]
    best = None
    for h in row.get("history", []):
        if h["t"] <= b:
            best = h
    return best


def run(config, name, t_max=10.0):
    cfg = CONFIGS[config]
    out_dir = os.path.join(RES, "..", "study31") if name == "prose" else RES
    os.makedirs(out_dir, exist_ok=True)
    f = f"{out_dir}/{config}_{name}.json"
    res = json.load(open(f)) if os.path.exists(f) else {"config": config, "cfg": cfg, "set": name, "t_max": t_max, "rows": []}
    done = {r["name"] for r in res["rows"]}
    E = sx.Engine()
    E.lib.sx_set_max_values(20_000_000)
    E.lib.sx_set_max_bytes(3_000_000_000)
    E.set_split(bool(cfg.get("split")))
    E.set_patience(cfg.get("pat", 0))
    if cfg.get("model"):
        import lightgbm as lgb
        E.set_model(lgb.Booster(model_file=f"{run30.CACHE}/scorer30_{100 if name == 'dev' else 32}.txt"))
    for t in tasks(name):
        if t["name"] in done:
            continue
        ins, outs = t["train_in"], t["train_out"]
        row = {"name": t["name"], "train": len(outs), "test": len(t["test_out"])}
        if not outs or not all(isinstance(o, str) for o in outs) or not all(isinstance(x, str) for e in ins + t["test_in"] for x in e):
            row["skipped"] = True
            res["rows"].append(row)
            continue
        c = bustle.constants(ins, outs)
        nin = len(ins[0])
        test_in = t["test_in"]
        names = [f"in{k + 1}" for k in range(nin)]
        E.set_leaf_weights(None)
        if cfg.get("views"):                             # date, time and number parts as extra input columns
            import views
            cols, vnames = views.views(ins + test_in, len(ins), outs)
            ext = [row + [col[i] for col in cols] for i, row in enumerate(ins + test_in)]
            ins, test_in = ext[:len(ins)], ext[len(ins):]
            E.set_leaf_weights([1] * len(c) + [1] * nin + [int(cfg["views"])] * len(cols))
            row["views"] = len(cols)
            names += vnames
        unl = (test_in[:cfg["unl_max"]] if cfg.get("unl_max") else test_in) if cfg.get("unl") else None
        r = E.search(ins, outs, c, time_limit=t_max, maxb=64, model=bool(cfg.get("model")), zref=-3.0, unlabeled=unl,
                     cons_pen=cfg.get("pen", 0), piece_pen=cfg.get("ppen", 0))

        def judge(prog, t_found, w):
            tree = run30.lit(prog, c)
            return {"t": round(t_found, 4), "weight": w, "program": run30.show(tree, names),
                    "fits": run30.right_on(tree, ins, outs, filt=False),
                    "right": run30.right_on(tree, test_in, t["test_out"], filt=False) if t["test_out"] else None,
                    "share": share(tree, test_in, t["test_out"]) if t["test_out"] else None}
        row["history"] = [judge(p, tt, w) for tt, w, p in r["history"]]
        row["final"] = judge(r["prog"], r["cpu"], r["weight"]) if r["found"] else None
        row.update({"cpu_end": round(r["cpu"], 3), "values": r["values"], "cap": r["cap"], "pieces": r["pieces"]})
        res["rows"].append(row)
        json.dump(res, open(f, "w"))
        a = row["final"]
        print(config, name, t["name"], a and a["right"], a and a["program"][:80], flush=True)
    json.dump(res, open(f, "w"), indent=1)


def table():
    lines = []
    for f in sorted(glob.glob(f"{RES}/*.json")):
        res = json.load(open(f))
        rows = [r for r in res["rows"] if not r.get("skipped")]
        rr = [r for r in rows if r["test"] > 0]
        cells = []
        for b in BUDGETS:
            if b > res["t_max"]:
                continue
            s = sum(1 for r in rows if answer_at(r, b))
            ok = sum(1 for r in rr if (answer_at(r, b) or {}).get("right"))
            cells.append(f"{b:g}s {s:3d}/{ok:3d}")
        lines.append(f"{res['config']:22s} {res['set']:7s} n={len(rows):3d} (test {len(rr):3d})  solved/right: " + "  ".join(cells))
    print("\n".join(lines))


if __name__ == "__main__":
    if sys.argv[1] == "table":
        table()
    else:
        kw = dict(a.split("=") for a in sys.argv[3:])
        run(sys.argv[1], sys.argv[2], float(kw.get("t", 10)))
