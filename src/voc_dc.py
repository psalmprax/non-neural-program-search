"""The DeepCoder-style language (studies 11-27) as a vocabulary of xe.c, under the benchmark's interpreter
(run24.bench()). Used only to check that xe.c reproduces oeg.c."""
import ctypes

import deepcoder as DC
import run24 as R24

R24.bench()
NAME = "dc"
ELEM = ctypes.c_int8
MAXLEN = 10
N_EX = 5
FUNCS = DC.FUNCS
NAMES = DC.NAMES
SIGS = DC.SIGS
MIN_OUT = 3
DOM_SETUP = (DC.CAP, int(DC.FUNCS[DC.NAMES.index("TAKE")][3](-1, [1, 2]) is not None))


def apply(f, args):
    return DC.apply(f, args)


def sample_inputs(rng, sig):
    return R24.sample_inputs(rng, sig, dict(R24.SPECS["bench"], n_ex=5))


def to_codes(v):
    return list(v)


def from_codes(c):
    return list(c)
