"""Run from this directory with stim==1.16.0."""
from candidates import generate, baseline_config, cfg, Geometry


def check():
    base = baseline_config()
    assert generate(0, None) == [base]
    pool = generate(0, base) + generate(1, base)
    assert pool == [cfg(26, 1, 5), cfg(6, 5, 1), cfg(6, 6, 0)]
    assert not generate(2, base)
    for d in (3, 5, 7, 9):
        g = Geometry(d*d+1, 1, d)
        assert g.distance == [d, d] and g.n == d*d+1
        assert g.rank == [(d*d-1)//2]*2
        for axis in ("x", "z"):
            c = g.circuit(axis, 8)
            assert c.num_observables == 2
            c.detector_error_model()
    assert generate(0, pool[0]) == [cfg(26, 1, 21)]
    for bad in [(5, 5, 0), (6, 3, 2), (4, 1, 1), (4, 0, 0)]:
        try:
            Geometry(*bad)
        except ValueError:
            continue
        raise AssertionError(bad)


if __name__ == "__main__":
    check()
    print("R6 proposals, rank, distance and both circuit bases passed")
