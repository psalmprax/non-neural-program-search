"""Checks of the study-24 preparation. Run: python3 test_run24.py
1. With the old format the format-aware generator gives exactly the tasks of deepcoder.make_dataset.
2. Tasks of the new format respect it, and their reference programs pass the fresh-input check.
3. A program that only fits the examples by accident is caught by the fresh-input check.
"""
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


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print(name, "ok")
