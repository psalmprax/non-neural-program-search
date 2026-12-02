"""Python side of cmx.c: integer context mixing with one shared model and a small state per entity.

    m = CMX(nbits=8)                     # a new model; or CMX.load(path)
    e = m.entity()                       # a new entity's state: bytes, cmx_ent_size() of them
    costs, e = m.score(e, symbols, mode=7)   # bits per symbol (float, from Q16 integers); learn shared tables,
                                             # mixer and the entity (mode 7) or the entity only (4: frozen model)
    data, e2 = m.compress(e, symbols); out, e3 = m.decompress(e, data, len(symbols))
    m.save(path)

An entity state is plain bytes: keep it wherever the account's record is kept and pass it back with its next
events. With a frozen model (mode 4) the costs of an entity's events depend only on the model, that entity's state
and its events, not on other entities or on the order in which entities are scored.
"""
import ctypes
import hashlib
import os
import subprocess
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.environ.get("NNPS_BUILD", os.path.join(os.path.expanduser("~"), ".cache", "nnps"))
FLAGS = ("-O2",)


def build(flags=FLAGS):
    src = os.path.join(HERE, "cmx.c")
    key = hashlib.sha256(open(src, "rb").read() + " ".join(flags).encode()).hexdigest()[:16]
    os.makedirs(CACHE, exist_ok=True)
    so = os.path.join(CACHE, f"libcmx_{key}.so")
    if not os.path.exists(so):
        fd, tmp = tempfile.mkstemp(suffix=".so", dir=CACHE)
        os.close(fd)
        subprocess.check_call(["gcc", *flags, "-shared", "-fPIC", "-std=c11", "-o", tmp, src])
        os.replace(tmp, so)
    return so


def _lib(flags=FLAGS):
    lib = ctypes.CDLL(build(flags))
    P, I, LL, VP, U8 = ctypes.POINTER, ctypes.c_int, ctypes.c_longlong, ctypes.c_void_p, ctypes.c_uint8
    lib.cmx_new.restype = VP
    lib.cmx_new.argtypes = [I, I, I, I, I, I]
    lib.cmx_load.restype = VP
    lib.cmx_load.argtypes = [ctypes.c_char_p]
    lib.cmx_save.argtypes = [VP, ctypes.c_char_p]
    lib.cmx_free.argtypes = [VP]
    lib.cmx_ent_size.argtypes = [VP]
    lib.cmx_ent_new.argtypes = [VP, P(U8)]
    lib.cmx_score.argtypes = [VP, P(U8), P(ctypes.c_int32), P(LL), LL, I, P(LL)]
    lib.cmx_compress.restype = LL
    lib.cmx_compress.argtypes = [VP, P(U8), P(ctypes.c_int32), P(LL), LL, I, P(U8), LL]
    lib.cmx_decompress.argtypes = [VP, P(U8), P(U8), LL, P(LL), LL, I, P(ctypes.c_int32)]
    lib.cmx_model_size.restype = LL
    lib.cmx_model_size.argtypes = [VP]
    lib.cmx_save_buf.argtypes = [VP, P(U8)]
    lib.cmx_load_buf.restype = VP
    lib.cmx_load_buf.argtypes = [P(U8), LL]
    lib.cmx_fingerprint.restype = ctypes.c_uint64
    lib.cmx_fingerprint.argtypes = [VP]
    return lib


class CMX:
    def __init__(self, nbits=8, hbits=20, lbits=8, limit_g=255, limit_l=60, lr=6, flags=FLAGS, _handle=None, _lib_=None):
        self.lib = _lib_ or _lib(flags)
        self.h = _handle or self.lib.cmx_new(nbits, hbits, lbits, limit_g, limit_l, lr)
        if not self.h:
            raise ValueError("cmx_new: bad parameters or no memory")
        self.nbits = nbits
        self.esize = self.lib.cmx_ent_size(self.h)

    @classmethod
    def load(cls, path, flags=FLAGS):
        lib = _lib(flags)
        h = lib.cmx_load(os.fsencode(path))
        if not h:
            raise ValueError(f"cmx_load: cannot read {path}")
        m = cls.__new__(cls)
        m.lib, m.h = lib, h
        m.esize = lib.cmx_ent_size(h)
        return m

    def to_bytes(self):
        """the model as little-endian bytes (the same on every machine; a file written by save() holds these)"""
        n = self.lib.cmx_model_size(self.h)
        b = (ctypes.c_uint8 * n)()
        self.lib.cmx_save_buf(self.h, b)
        return bytes(b)

    @classmethod
    def from_bytes(cls, data, flags=FLAGS):
        lib = _lib(flags)
        buf = (ctypes.c_uint8 * len(data)).from_buffer_copy(data)
        h = lib.cmx_load_buf(buf, len(data))
        if not h:
            raise ValueError("cmx_load_buf: not a cmx model")
        m = cls.__new__(cls)
        m.lib, m.h = lib, h
        m.esize = lib.cmx_ent_size(h)
        return m

    def save(self, path):
        if self.lib.cmx_save(self.h, os.fsencode(path)):
            raise OSError(f"cmx_save: cannot write {path}")

    def __del__(self):
        if getattr(self, "h", None):
            self.lib.cmx_free(self.h)
            self.h = None

    def fingerprint(self):
        return int(self.lib.cmx_fingerprint(self.h))

    def entity(self):
        b = (ctypes.c_uint8 * self.esize)()
        self.lib.cmx_ent_new(self.h, b)
        return bytes(b)

    @staticmethod
    def _arrays(sym, aux):
        s = np.ascontiguousarray(sym, dtype=np.int32)
        a = None if aux is None else np.ascontiguousarray(aux, dtype=np.int64)
        if a is not None and len(a) != len(s):
            raise ValueError("aux: one context per symbol")
        return s, a

    def _ent(self, e):
        if len(e) != self.esize:
            raise ValueError(f"an entity state has {self.esize} bytes")
        return (ctypes.c_uint8 * self.esize).from_buffer_copy(e)

    def score(self, e, sym, aux=None, mode=7):
        """(bits of each symbol, the entity's new state)"""
        q, e2 = self.score_q16(e, sym, aux, mode)
        return q / 65536.0, e2

    def score_q16(self, e, sym, aux=None, mode=7):
        """(the exact integer costs, Q16 bits, as int64; the entity's new state)"""
        s, a = self._arrays(sym, aux)
        eb = self._ent(e)
        cost = np.zeros(len(s), dtype=np.int64)
        r = self.lib.cmx_score(self.h, eb, s.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
                               None if a is None else a.ctypes.data_as(ctypes.POINTER(ctypes.c_longlong)), len(s), int(mode),
                               cost.ctypes.data_as(ctypes.POINTER(ctypes.c_longlong)))
        if r:
            raise ValueError("a symbol outside 0 .. 2^nbits - 1" if r == -2 else "no memory")
        return cost, bytes(eb)

    def compress(self, e, sym, aux=None, mode=4):
        s, a = self._arrays(sym, aux)
        eb = self._ent(e)
        cap = 64 + 32 * len(s)                         # at most 12 bits a coded bit, 16 bits a symbol
        out = (ctypes.c_uint8 * cap)()
        n = self.lib.cmx_compress(self.h, eb, s.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
                                  None if a is None else a.ctypes.data_as(ctypes.POINTER(ctypes.c_longlong)), len(s), int(mode), out, cap)
        if n < 0:
            raise ValueError("cmx_compress failed")
        return bytes(out[:n]), bytes(eb)

    def decompress(self, e, data, n, aux=None, mode=4):
        a = None if aux is None else np.ascontiguousarray(aux, dtype=np.int64)
        eb = self._ent(e)
        buf = (ctypes.c_uint8 * max(1, len(data))).from_buffer_copy(data or b"\0")
        out = np.zeros(n, dtype=np.int32)
        if self.lib.cmx_decompress(self.h, eb, buf, len(data), None if a is None else a.ctypes.data_as(ctypes.POINTER(ctypes.c_longlong)),
                                   n, int(mode), out.ctypes.data_as(ctypes.POINTER(ctypes.c_int32))):
            raise ValueError("cmx_decompress failed")
        return out.tolist(), bytes(eb)
