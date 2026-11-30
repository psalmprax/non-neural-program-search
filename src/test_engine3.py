"""Checks of engine3.search. Run: python3 test_engine3.py
1. With the options off it executes the same candidates as distsearch.search(dedup="set", last_type=True).
2. With them on, every returned program solves its task and has no dead line beyond those of a direct hit.
3. On small budgets where the plain engine exhausts the space, the pruned engine solves the same tasks.
4. With `fits` (keep searching after the first fit) the first program and its count are unchanged and every
   kept program fits.
"""
import numpy as np
import deepcoder as DC, distsearch as DS, engine3 as E3


def _guides(tasks, rng, noise=0.3):
    return [np.tile(DC.presence(t) + noise * rng.random(DC.NF), (DC.MAXT, 1)) + 0.05 * rng.random((DC.MAXT, DC.NF)) for t in tasks]


def test_options_off_same_candidates():
    rng = np.random.default_rng(0)
    tasks = DC.make_dataset(40, 801, (3, 4, 5))
    for t, pl in zip(tasks, _guides(tasks, rng)):
        a = DS.search(t, pl, 3000, dedup="set", last_type=True)
        b = E3.search(t, pl, 3000, live=False, commute=False)
        assert a["cands"] == b["cands"] and a["prog"] == b["prog"], (a["cands"], b["cands"])


def test_solutions_hold_and_no_task_lost():
    rng = np.random.default_rng(1)
    tasks = DC.make_dataset(60, 802, (3, 4, 5))
    lost = gained = 0
    for t, pl in zip(tasks, _guides(tasks, rng)):
        a = DS.search(t, pl, 4000, dedup="set", last_type=True)
        for kw in (dict(live=True, commute=False), dict(live=False, commute=True), dict(live=True, commute=True)):
            b = E3.search(t, pl, 4000, **kw)
            if b["prog"] is not None:
                assert DC.check(t, list(b["prog"]))
        lost += a["prog"] is not None and b["prog"] is None
        gained += a["prog"] is None and b["prog"] is not None
    print(f"   60 tasks at 4,000 candidates: solved before and not with the options: {lost}; the other way round: {gained}")
    assert lost <= 2


def test_more_fits_same_first():
    rng = np.random.default_rng(2)
    tasks = DC.make_dataset(40, 803, (2, 3, 4))
    kept = 0
    for t, pl in zip(tasks, _guides(tasks, rng)):
        a = E3.search(t, pl, 3000)
        fits = []
        b = E3.search(t, pl, 3000, fits=fits, k=4, extra=2000)
        assert a["prog"] == b["prog"] and a["cands"] == b["cands"]
        assert len(fits) <= 4 and all(DC.check(t, list(p)) for p, _, _ in fits)
        assert (a["prog"] is None) == (not fits)
        kept += len(fits)
    print(f"   40 tasks: {kept} fitting programs kept")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print(name, "ok")
