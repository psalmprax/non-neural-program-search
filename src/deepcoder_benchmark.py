"""Shared Study 24 interpreter and sampling contract, independent of study runners.

The benchmark switch intentionally preserves the historical process-global
DeepCoder mutation and restoration semantics. It is not thread-isolated.
"""
import deepcoder as DC

SPECS = {"old": dict(n_ex=5, llen=(5, 10), val=(DC.LO, DC.HI), ival=(0, 8), min_out=5),
         "new": dict(n_ex=3, llen=(1, 5), val=(-50, 50), ival=(0, 5), min_out=3)}
RANGES = (2, 5, 10, 25, 50)
SPECS["bench"] = dict(n_ex=3, llen=(0, 5), val=(-50, 50), ival=(0, 5), min_out=3, ranges=RANGES, tries=10 ** 6)
BENCH = False
_ORIG = None


def _keep_original():
    global _ORIG
    if _ORIG is None:
        _ORIG = (DC.FUNCS[DC.NAMES.index("TAKE")], DC.FUNCS[DC.NAMES.index("DROP")], DC.CAP)


def bench():
    """Use the historical benchmark bounds and Python-slice TAKE/DROP rules."""
    global BENCH
    _keep_original()
    DC.FUNCS[DC.NAMES.index("TAKE")] = ("TAKE", (DC.I_, DC.L_), DC.L_, lambda n, x: x[:n])
    DC.FUNCS[DC.NAMES.index("DROP")] = ("DROP", (DC.I_, DC.L_), DC.L_, lambda n, x: x[n:])
    DC.CAP = 50
    BENCH = True


def unbench():
    """Restore the original entries captured by the first benchmark switch."""
    global BENCH
    if _ORIG is not None:
        DC.FUNCS[DC.NAMES.index("TAKE")], DC.FUNCS[DC.NAMES.index("DROP")], DC.CAP = _ORIG
    BENCH = False


def sample_inputs(rng, sig, sp):
    if sp.get("ranges"):                                       # a range per list: small values are common, as they must be under a value bound of 50
        out = []
        for t in sig:
            if t == DC.L_:
                r = rng.choice(sp["ranges"])
                out.append([rng.randint(-r, r) for _ in range(rng.randint(*sp["llen"]))])
            else:
                out.append(rng.randint(*sp["ival"]))
        return out
    return [[rng.randint(*sp["val"]) for _ in range(rng.randint(*sp["llen"]))] if t == DC.L_ else rng.randint(*sp["ival"]) for t in sig]
