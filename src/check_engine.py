"""Engine check: does the current xe.c do exactly what a reference build does? For the first 12 tasks of each
study 29 test cell, plain, scorer, alternation and copy modes (searches capped at 300,000 candidates), and the
exact search: same candidates run, same values, same program. python3 check_engine.py <dir of the reference
build (xe.c, xe.py, dom_*.h)>"""
import importlib.util
import os
import sys

import run29
import vocab
import xe


def load(build):
    spec = importlib.util.spec_from_file_location("xe_ref", os.path.join(build, "xe.py"))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def main(build):
    ref = load(build)
    bad = n = 0
    for voc in run29.VOCS:
        V = run29.V_(voc)
        EA, EB = ref.Engine(V), xe.Engine(V)
        AA, AB = run29.Arms(EA, voc, 32), run29.Arms(EB, voc, 32)
        ts = run29.load_tasks(voc, "test29")
        for L in run29.cells(voc):
            for i in [i for i, t in enumerate(ts) if len(t["prog"]) == L][:12]:
                t = ts[i]
                for mode in ("plain", "gen", "alt", "dupl2"):
                    out = []
                    for E, A in ((EA, AA), (EB, AB)):
                        model = mode in ("gen", "alt")
                        if model:
                            A.scorer("gen")
                        E.set_alt(mode == "alt"); E.set_dupl(2 if mode == "dupl2" else 0)
                        r = E.search(t, model=model, zref=-3, maxl=L, max_exec=300000, perm=vocab.order(V, 1))
                        E.set_alt(False); E.set_dupl(0)
                        out.append((r["exec"], r["prog"], r["values"], r["scored"]))
                    n += 1
                    if out[0] != out[1]:
                        bad += 1
                        print("differs:", voc, i, mode, out)
                ex = [E.exact(t, L - 1) for E in (EA, EB)]
                n += 1
                if (ex[0]["exec"], ex[0]["prog"]) != (ex[1]["exec"], ex[1]["prog"]):
                    bad += 1
                    print("exact differs:", voc, i)
    print(f"{n - bad} of {n} searches identical to the reference build")
    return bad


if __name__ == "__main__":
    sys.exit(1 if main(sys.argv[1]) else 0)
