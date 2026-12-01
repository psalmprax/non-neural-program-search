"""Study 29 audit (exploratory, on study 28's test tasks, which are already open): does the exact pair filter remove
the CPU time spent on argument pairs that cannot fit, and does it change any result? For the first 40 tasks of each
cell, plain and gen, order 1, training seed 32, 1 CPU second, run solo: the study 28 engine (build A) and the study 29
engine (build B) give the program found and the candidates run per CPU second; a profiling build of B gives the share
of CPU cycles on pairs skipped or rejected without running a line.
python3 audit29a.py <voc> <dir of build A> <dir of profiling build of B> -> results/audit29a_masks_<voc>.json (first version of the filter: masks only)"""
import ctypes
import importlib.util
import json
import os
import sys

import run28
import vocab
import xe

RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")


def load(build):
    spec = importlib.util.spec_from_file_location("xe_" + os.path.basename(build), os.path.join(build, "xe.py"))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def main(voc, build_a, build_p):
    V = run28.V_(voc)
    engines = {"A": load(build_a).Engine(V), "B": xe.Engine(V)}
    EP = load(build_p).Engine(V)
    for E in list(engines.values()) + [EP]:
        E.set_lazy(True)
    ts = run28.load_tasks(voc, "test28")
    out = {}
    for L in run28.cells(voc):
        idx = [i for i, t in enumerate(ts) if len(t["prog"]) == L][:40]
        for arm in ("plain", "gen"):
            for E in list(engines.values()) + [EP]:
                if arm == "gen":
                    run28.use_scorer(E, voc, 32, "gen")
            row = {}
            for k, E in engines.items():
                found, cpu, execs = [], 0.0, 0
                for i in idx:
                    r = E.search(ts[i], model=arm == "gen", zref=-3, maxl=L, time_limit=1.0, perm=vocab.order(V, 1))
                    found.append(r["lines"] is not None)
                    cpu += r["cpu"]; execs += r["exec"]
                row[k] = {"found": found, "cpu": cpu, "execs": execs}
            skip_cyc = tot_cyc = 0.0
            for i in idx:
                nin, types, cells, tt, tgt, nex = EP.arrays(ts[i])
                o, c = (ctypes.c_longlong * 64)(), ctypes.c_double()
                EP.lib.xe_search(nin, types, cells, tt, tgt, nex, L, EP._costs(None), int(arm == "gen"), 1.0, -3.0, 8, 0, 1.0,
                                 EP._perm(vocab.order(V, 1)), 0, None, None, None, None, 0, 0, 1, o, ctypes.byref(c))
                if o[45]:
                    skip_cyc += o[48] * o[44] / o[45]
                tot_cyc += o[49]
            a, b = row["A"], row["B"]
            res = {"tasks": len(idx), "found A": sum(a["found"]), "found B": sum(b["found"]),
                   "same outcome on every task": a["found"] == b["found"],
                   "candidates run per CPU second A": round(a["execs"] / a["cpu"]), "candidates run per CPU second B": round(b["execs"] / b["cpu"]),
                   "share of CPU cycles on skipped or rejected pairs, B (estimated)": round(skip_cyc / tot_cyc, 3) if tot_cyc else None}
            out[f"{L} lines {arm}"] = res
            print(voc, L, arm, res, flush=True)
    json.dump(out, open(f"{RES}/audit29a_masks_{voc}.json", "w"), indent=1)


if __name__ == "__main__":
    main(*sys.argv[1:4])
