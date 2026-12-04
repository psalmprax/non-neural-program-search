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
    P, CI, LL, VP, U8, U32, U64 = (
        ctypes.POINTER, ctypes.c_int, ctypes.c_longlong, ctypes.c_void_p,
        ctypes.c_uint8, ctypes.c_uint32, ctypes.c_uint64,
    )
    lib.cmx_new.restype = VP
    lib.cmx_new.argtypes = [CI, CI, CI, CI, CI, CI]
    lib.cmx_load.restype = VP
    lib.cmx_load.argtypes = [ctypes.c_char_p]
    lib.cmx_save.argtypes = [VP, ctypes.c_char_p]
    lib.cmx_free.argtypes = [VP]
    lib.cmx_ent_size.argtypes = [VP]
    lib.cmx_nbits.argtypes = [VP]
    lib.cmx_ent_new.argtypes = [VP, P(U8)]
    lib.cmx_score.argtypes = [VP, P(U8), P(ctypes.c_int32), P(LL), LL, CI, P(LL)]
    lib.cmx_score_base.argtypes = [VP, P(U8), P(ctypes.c_int32), P(LL), P(U32), LL, CI, P(LL)]
    lib.cmx_score_gated.argtypes = [VP, P(U8), P(ctypes.c_int32), P(LL), P(U32), LL, CI, LL, P(LL), P(U8)]
    lib.cmx_next_dist.argtypes = [VP, P(U8), LL, P(U32), P(U64)]
    lib.cmx_compress.restype = LL
    lib.cmx_compress.argtypes = [VP, P(U8), P(ctypes.c_int32), P(LL), LL, CI, P(U8), LL]
    lib.cmx_decompress.argtypes = [VP, P(U8), P(U8), LL, P(LL), LL, CI, P(ctypes.c_int32)]
    lib.cmx_model_size.restype = LL
    lib.cmx_model_size.argtypes = [VP]
    lib.cmx_save_buf.argtypes = [VP, P(U8)]
    lib.cmx_load_buf.restype = VP
    lib.cmx_load_buf.argtypes = [P(U8), LL]
    lib.cmx_fingerprint.restype = U64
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
        m.nbits = int(lib.cmx_nbits(h))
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
        m.nbits = int(lib.cmx_nbits(h))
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

    def _base_p(self, base_p, n):
        if base_p is None:
            return None
        V = 1 << self.nbits
        arr = np.asarray(base_p)
        if arr.ndim == 1:
            if n != 1 or len(arr) != V:
                raise ValueError(f"base_p shape must be ({n}, {V}) or ({V},) for n=1")
            arr = arr.reshape(1, V)
        elif arr.shape != (n, V):
            raise ValueError(f"base_p shape {arr.shape} != ({n}, {V})")
        if np.issubdtype(arr.dtype, np.unsignedinteger) and arr.dtype == np.uint32:
            return np.ascontiguousarray(arr, dtype=np.uint32)
        f = np.asarray(arr, dtype=np.float64)
        if not np.all(np.isfinite(f)) or np.any(f < 0):
            raise ValueError("base_p must be finite and non-negative")
        sums = f.sum(axis=1, keepdims=True)
        norm = np.where(sums > 0.0, f / np.where(sums > 0.0, sums, 1.0), 1.0 / V)
        scaled = np.rint(norm * float(1 << 24)).astype(np.uint32)
        # Preserve strictly positive probabilities instead of rounding them to zero mass
        scaled = np.where((f > 0.0) & (scaled == 0), np.uint32(1), scaled)
        return np.ascontiguousarray(scaled, dtype=np.uint32)

    def score(self, e, sym, aux=None, mode=7, base_p=None):
        """(bits of each symbol, the entity's new state). mode=0 is strictly read-only."""
        q, e2 = self.score_q16(e, sym, aux, mode, base_p=base_p)
        return q / 65536.0, e2

    def score_q16(self, e, sym, aux=None, mode=7, base_p=None):
        """(the exact integer costs, Q16 bits, as int64; the entity's new state). mode=0 is strictly read-only."""
        s, a = self._arrays(sym, aux)
        bp = self._base_p(base_p, len(s))
        eb = self._ent(e)
        cost = np.zeros(len(s), dtype=np.int64)
        if bp is None:
            r = self.lib.cmx_score(
                self.h, eb, s.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
                None if a is None else a.ctypes.data_as(ctypes.POINTER(ctypes.c_longlong)), len(s), int(mode),
                cost.ctypes.data_as(ctypes.POINTER(ctypes.c_longlong)),
            )
        else:
            r = self.lib.cmx_score_base(
                self.h, eb, s.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
                None if a is None else a.ctypes.data_as(ctypes.POINTER(ctypes.c_longlong)),
                bp.ctypes.data_as(ctypes.POINTER(ctypes.c_uint32)), len(s), int(mode),
                cost.ctypes.data_as(ctypes.POINTER(ctypes.c_longlong)),
            )
        if r:
            raise ValueError("a symbol outside 0 .. 2^nbits - 1" if r == -2 else "no memory")
        return cost, bytes(eb)

    def score_gated(self, e, sym, aux=None, mode=4, max_bits=float("inf"), base_p=None):
        """Anomaly-safe gated scoring: scores each symbol read-only first, and commits entity/model updates
        ONLY when its surprise < max_bits. Returns (bits, new_entity_bytes, committed_bool_mask)."""
        s, a = self._arrays(sym, aux)
        bp = self._base_p(base_p, len(s))
        eb = self._ent(e)
        cost = np.zeros(len(s), dtype=np.int64)
        committed = np.zeros(len(s), dtype=np.uint8)
        max_q16 = (1 << 62) if not np.isfinite(max_bits) else int(round(float(max_bits) * 65536.0))
        r = self.lib.cmx_score_gated(
            self.h, eb, s.ctypes.data_as(ctypes.POINTER(ctypes.c_int32)),
            None if a is None else a.ctypes.data_as(ctypes.POINTER(ctypes.c_longlong)),
            None if bp is None else bp.ctypes.data_as(ctypes.POINTER(ctypes.c_uint32)),
            len(s), int(mode), max_q16,
            cost.ctypes.data_as(ctypes.POINTER(ctypes.c_longlong)),
            committed.ctypes.data_as(ctypes.POINTER(ctypes.c_uint8)),
        )
        if r:
            raise ValueError("a symbol outside 0 .. 2^nbits - 1" if r == -2 else "no memory")
        return cost / 65536.0, bytes(eb), committed.astype(bool)

    def next_dist(self, e, aux=0, base_p=None):
        """Read-only full V-way predictive next-symbol distribution (sums to 1.0; does not mutate model or entity)."""
        V = 1 << self.nbits
        bp = self._base_p(base_p, 1)
        eb = self._ent(e)
        out = np.zeros(V, dtype=np.uint64)
        r = self.lib.cmx_next_dist(
            self.h, eb, int(aux),
            None if bp is None else bp.ctypes.data_as(ctypes.POINTER(ctypes.c_uint32)),
            out.ctypes.data_as(ctypes.POINTER(ctypes.c_uint64)),
        )
        if r:
            raise ValueError("cmx_next_dist failed")
        return out.astype(np.float64) / float(1 << 48)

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
