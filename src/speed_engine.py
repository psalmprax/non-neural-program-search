"""Engine hardening: CPU time on the same work for a reference build, the default build and the reentrant build.
First 15 tasks of each study 29 test cell, plain and gen (order 1, training seed 32), each search capped at 2
million candidates; the three must run the same candidates. python3 speed_engine.py <dir of the reference build>
-> results/speed_engine.json"""
import importlib.util
import json
import os
import sys

import run29
import vocab
import xe


def main(build):
    spec = importlib.util.spec_from_file_location("xe_ref", os.path.join(build, "xe.py"))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    out = {}
    for voc in run29.VOCS:
        V = run29.V_(voc)
        engines = {"reference": m.Engine(V), "default": xe.Engine(V), "reentrant": xe.Engine(V, reentrant=True)}
        arms = {k: run29.Arms(E, voc, 32) for k, E in engines.items()}
        ts = run29.load_tasks(voc, "test29")
        for L in run29.cells(voc):
            idx = [i for i, t in enumerate(ts) if len(t["prog"]) == L][:15]
            for arm in ("plain", "gen"):
                cpu, ex = {}, {}
                for k, E in engines.items():
                    cpu[k] = 0.0; ex[k] = []
                    for i in idx:
                        if arm == "gen":
                            arms[k].scorer("gen")
                        r = E.search(ts[i], model=arm == "gen", zref=-3, maxl=L, max_exec=2000000, perm=vocab.order(V, 1))
                        cpu[k] += r["cpu"]; ex[k].append(r["exec"])
                assert ex["reference"] == ex["default"] == ex["reentrant"], (voc, L, arm)
                res = {k: round(v, 2) for k, v in cpu.items()}
                res["default / reference"] = round(cpu["default"] / cpu["reference"], 3)
                res["reentrant / default"] = round(cpu["reentrant"] / cpu["default"], 3)
                out[f"{voc} {L} {arm}"] = res
                print(voc, L, arm, res, flush=True)
    json.dump(out, open(os.path.join(run29.RES, "speed_engine.json"), "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1])
