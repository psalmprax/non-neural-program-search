"""Study 28 audit, part 2 (exploratory): the share of a search's CPU time spent on argument pairs that are skipped or
rejected without running a line. Uses a separate build of xe.c with -DPROFREJ (cycle counter read on one pair in
256); the normal build has none of it. Runs: the first 40 tasks of each cell, plain and gen, order 1, training seed
32, 1 CPU second. python3 audit28b.py <voc> <dir with the PROFREJ build> -> results/audit28b_<voc>.json"""
import ctypes
import importlib.util
import json
import os
import sys

import run28
import vocab

RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")


def main(voc, build):
    spec = importlib.util.spec_from_file_location("xp", os.path.join(build, "xe.py"))
    xp = importlib.util.module_from_spec(spec); spec.loader.exec_module(xp)
    V = run28.V_(voc)
    E = xp.Engine(V)
    E.set_lazy(True)
    ts = run28.load_tasks(voc, "test28")
    out = {}
    for L in run28.cells(voc):
        for arm in ("plain", "gen"):
            if arm == "gen":
                run28.use_scorer(E, voc, 32, "gen")
            skip_cyc = tot_cyc = 0.0
            pairs = skips = 0
            for i in [i for i, t in enumerate(ts) if len(t["prog"]) == L][:40]:
                nin, types, cells, tt, tgt, nex = E.arrays(ts[i])
                o, cpu = (ctypes.c_longlong * 64)(), ctypes.c_double()
                E.lib.xe_search(nin, types, cells, tt, tgt, nex, L, E._costs(None), int(arm == "gen"), 1.0, -3.0, 8, 0, 1.0, E._perm(vocab.order(V, 1)),
                                0, None, None, None, None, 0, 0, 1, o, ctypes.byref(cpu))
                pr_cyc, pr_n, pa_cyc, pa_n, skipped, total = (o[44], o[45], o[46], o[47], o[48], o[49])
                if pr_n:
                    skip_cyc += skipped * pr_cyc / pr_n
                tot_cyc += total
                pairs += o[42]; skips += skipped
            out[f"{L} lines {arm}"] = {"argument pairs": int(pairs), "skipped or rejected without running": int(skips),
                                       "share of CPU cycles on those (estimated)": round(skip_cyc / tot_cyc, 3)}
            print(voc, L, arm, out[f"{L} lines {arm}"], flush=True)
    json.dump(out, open(f"{RES}/audit28b_{voc}.json", "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
