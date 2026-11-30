"""Side contexts for composite tokens (tokctx.py): with the number of categories fixed on the training stream, a
test stream gets the same keys whatever its own largest category; without it (study 18) the keys can differ.
Run: python3 test_side.py"""
import numpy as np

import tokctx

LOW = 2
rng = np.random.default_rng(0)


def stream(cats, n):
    return (rng.choice(cats, n) << LOW) + rng.integers(0, 1 << LOW, n)


def test_fixed_K_same_keys():
    train = stream(np.arange(6), 400)                  # categories 0-5
    test = stream(np.arange(4), 300)                   # only 0-3
    names = ["cat1", "cat2", "cat3", "cat4", "set8", "set32", "ever", "last", "rate16", "cat2*last"]
    both = np.r_[train, -1, test]
    a = tokctx.side_contexts(test, LOW, 0, names, cap=50, K=6)
    b = tokctx.side_contexts(both, LOW, 0, names, cap=50, K=6)[len(train) + 1:]
    assert (a == b).all()
    old = tokctx.side_contexts(test, LOW, 0, names, cap=50)               # K taken from this stream: 4
    assert (old[:, names.index("cat2")] != b[:, names.index("cat2")]).any()


def test_unseen_category_is_no_token():
    test = np.r_[np.array([7 << LOW]), stream(np.arange(3), 50)]       # category 7 never seen in training
    a = tokctx.side_contexts(test, LOW, 0, ["cat1"], K=6)
    assert a[1, 0] == 6                                                 # the token before is coded as "no token"


def test_old_mode_unchanged():
    s = np.r_[stream(np.arange(5), 200), -1, stream(np.arange(5), 100)]
    names = ["cat1", "cat3", "set8", "ever", "last", "cat2*last"]
    a = tokctx.side_contexts(s, LOW, 0, names, cap=40)
    h = np.where(s >= 0, s >> LOW, -1)
    assert a[:, 0].max() <= int(h.max()) + 1


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
