"""The DeepCoder-style language (studies 11-27) as a vocabulary of xe.c, under the benchmark's interpreter
(deepcoder_benchmark.bench()). Used only to check that xe.c reproduces oeg.c."""
import ctypes

import deepcoder as DC
import deepcoder_benchmark as benchmark

benchmark.bench()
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
    return benchmark.sample_inputs(rng, sig, dict(benchmark.SPECS["bench"], n_ex=5))


def to_codes(v):
    return list(v)


def from_codes(c):
    return list(c)
