"""Checks of the study-24 preparation. Run: python3 test_run24.py
1. With the old format the format-aware generator gives exactly the tasks of deepcoder.make_dataset.
2. Tasks of the new format respect it, and their reference programs pass the fresh-input check.
3. A program that only fits the examples by accident is caught by the fresh-input check.
"""
import subprocess
import sys
from pathlib import Path

import deepcoder as DC
import run24 as Q


def test_old_format_is_unchanged():
    for seed, T in ((5, (3, 4, 5)), (301, (1, 2, 3, 4, 5))):
        assert Q.make_dataset(150, seed, T, "old") == DC.make_dataset(150, seed, T)


def test_new_format_and_fresh_inputs():
    sp, n_wrong = Q.SPECS["new"], 0
    for i, t in enumerate(Q.make_dataset(300, 9, (2, 3, 4), "new")):
        assert len(t["ins"]) == sp["n_ex"] and DC.check(t, t["prog"])
        for ins in t["ins"]:
            for x, ty in zip(ins, t["sig"]):
                if ty == DC.L_:
                    assert sp["llen"][0] <= len(x) <= sp["llen"][1] and all(sp["val"][0] <= v <= sp["val"][1] for v in x)
                else:
                    assert sp["ival"][0] <= x <= sp["ival"][1]
        ref = [[DC.NAMES[f], list(a)] for f, a in t["prog"]]
        assert Q.generalizes(t, ref, i, "new")
        if t["sig"] == [DC.L_] and t["out_type"] == DC.L_:      # another one-line program: wrong unless it happens to be equivalent
            for f in range(DC.NF):
                if DC.FUNCS[f][1] == (DC.L_,) and DC.FUNCS[f][2] == DC.L_ and [(f, (0,))] != list(t["prog"]):
                    if DC.check(t, [(f, (0,))]) and not Q.generalizes(t, [[DC.NAMES[f], [0]]], i, "new"):
                        n_wrong += 1
    print(f"   one-line programs that fit the 3 examples of some task and fail on fresh inputs: {n_wrong}")


def _benchmark_interpreter_checks():
    """Take and Drop as slices, the value bound of 50, and,
    when the converted benchmark files are present, all 6,000 reference programs giving the files' outputs."""
    import os
    Q.bench()
    take, drop, m4 = DC.NAMES.index("TAKE"), DC.NAMES.index("DROP"), DC.NAMES.index("MAP(*4)")
    assert DC.apply(take, [-1, [1, 2, 3]]) == [1, 2] and DC.apply(drop, [-2, [1, 2, 3]]) == [2, 3] and DC.apply(drop, [-7, [4]]) == [4]
    assert DC.apply(take, [2, [1, 2, 3]]) == [1, 2] and DC.apply(drop, [5, [1, 2, 3]]) == []
    assert DC.apply(m4, [[12]]) == [48] and DC.apply(m4, [[13]]) is None and DC.apply(DC.NAMES.index("ACCESS"), [-1, [1, 2]]) is None
    t = Q.make_dataset(50, 3, (3, 4), "bench")[7]
    fr = Q.fresh_inputs(t, 11)
    assert len(fr) == Q.N_FRESH and all(DC.run(list(t["prog"]), t["sig"], ins)[-1] == o for ins, o in fr)
    assert Q.right_on(t, [[DC.NAMES[f], list(a)] for f, a in t["prog"]], fr)
    if os.path.exists(f"{Q.CACHE}/exedec_tasks.json"):
        ts = Q.bench_tasks()
        assert len(ts) == 6000 and all(len(x["ins"]) == 3 and len(x["prog"]) <= DC.MAXT and DC.check(x, x["prog"]) for x in ts)
        print(f"   {len(ts)} reference programs of the benchmark agree with the switched interpreter")


def test_benchmark_interpreter():
    """Run the process-global historical interpreter switch in a child."""
    import deepcoder_benchmark as benchmark

    def snapshot():
        return (benchmark.BENCH, DC.CAP, DC.FUNCS[DC.NAMES.index("TAKE")],
                DC.FUNCS[DC.NAMES.index("DROP")])

    before = snapshot()
    subprocess.run([sys.executable, "-c",
                    "from test_run24 import _benchmark_interpreter_checks; "
                    "_benchmark_interpreter_checks()"],
                   cwd=Path(__file__).resolve().parent, check=True, timeout=120)
    assert snapshot() == before


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print(name, "ok")
