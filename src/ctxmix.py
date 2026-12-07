"""Python wrapper for ctxmix.c (study 18): a context-mixing sequence predictor.

    m = ContextMixer(nbits=8, orders=8, text=True, local_orders=(2, 3, 4), match=(5, 12))
    m.fit(train)                      # int32 array, -1 at stream (file, customer) boundaries
    nats = m.score(test)              # tables frozen; within a stream the local counts and the match model keep running
    nats = m.score(test, learn=True)  # adaptive: keeps learning while it predicts, as a compressor does

fit(train, delayed=True) trains the mixer on every training stream BEFORE that stream is added to the global tables,
which is the situation at test time (see ctxmix.c).

Counts tables are sized from the training data. See ctxmix.c for the model."""
import ctypes, os, subprocess

import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))
_SO = os.path.join(_HERE, "libctxmix.so")
TEXT_CAP = {2: 14, 3: 20, 4: 14, 5: 20, 6: 20}                 # log2 table sizes that are always enough for the small text contexts
TEXT_NAMES = ["word", "prev word + word", "symbol before last", "two symbols before last", "symbol above", "symbol above + last",
              "indentation", "line so far"]


def _lib():
    src = os.path.join(_HERE, "ctxmix.c")
    if not os.path.exists(_SO) or os.path.getmtime(_SO) < os.path.getmtime(src):
        tmp = f"{_SO}.{os.getpid()}.tmp"                       # build aside and rename: a running process keeps its copy
        subprocess.run(["gcc", "-O3", "-march=native", "-shared", "-fPIC", "-std=gnu11", "-o", tmp, src, "-lm"], check=True)
        os.replace(tmp, _SO)
    lib = ctypes.CDLL(_SO)
    P = np.ctypeslib.ndpointer
    lib.cm_new.restype = ctypes.c_void_p
    lib.cm_new.argtypes = [ctypes.c_int, ctypes.c_int, P(np.int32), P(np.int32), P(np.int32), P(np.int32), P(np.int32), ctypes.c_int, ctypes.c_int,
                           ctypes.c_double, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
    lib.cm_free.argtypes = [ctypes.c_void_p]
    lib.cm_set_mask.argtypes = [ctypes.c_void_p, ctypes.c_uint64]
    lib.cm_set_lr.argtypes = [ctypes.c_void_p, ctypes.c_double]
    lib.cm_set_opt.argtypes = [ctypes.c_void_p, ctypes.c_int]
    lib.cm_run.argtypes = [ctypes.c_void_p, P(np.int32), ctypes.c_int64, ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_int, P(np.float64)]
    lib.cm_rewind.argtypes = [ctypes.c_void_p, ctypes.c_int64]
    lib.cm_compress.restype = ctypes.c_int64
    lib.cm_compress.argtypes = [ctypes.c_void_p, P(np.int32), ctypes.c_int64, P(np.int32), ctypes.c_int, ctypes.c_int, P(np.uint8), ctypes.c_int64,
                                ctypes.c_int64, ctypes.c_void_p]
    lib.cm_decompress.argtypes = [ctypes.c_void_p, P(np.uint8), ctypes.c_int64, ctypes.c_int64, P(np.int32), ctypes.c_int, ctypes.c_int, P(np.int32)]
    lib.cm_generate.argtypes = [ctypes.c_void_p, ctypes.c_int64, P(np.int32), ctypes.c_double, ctypes.c_uint64]
    lib.cm_next_dist.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, P(np.float64)]
    return lib


def _distinct_contexts(sym, order):
    """Number of distinct contexts of the given order in the training symbols (hashed)."""
    if order == 0:
        return 1
    h = np.zeros(len(sym), dtype=np.uint64)
    x = (sym.astype(np.int64) + 2).astype(np.uint64)
    for j in range(1, order + 1):
        h[j:] = h[j:] * np.uint64(1000003) + x[:-j]
    return int(len(np.unique(h[order:])))


class ContextMixer:
    def __init__(self, nbits=8, orders=6, text=False, text_models=None, n_aux=0, local_orders=(), local_text=(), local_aux=(), fast_orders=(),
                 fast_aux=(), limit_fast=4, match=(5, 0), limit_g=255, limit_l=255, lr=0.01, opt="sgd", apm=True, hbits_max=22, hbits_local=18,
                 n_feat=0, node_mixer=False):
        """n_aux side contexts are supplied by the caller for every position (aux array); local_aux lists those that also get
        counts of their own inside the current stream. fast_orders / fast_aux: further local models whose counts stop at
        limit_fast, so that they follow what happened most recently. n_feat numeric inputs per position (feat array) go
        straight into the mixer; node_mixer adds weights chosen by the bits of the symbol decided so far."""
        self.nbits, self.V, self.n_aux = nbits, 1 << nbits, n_aux
        text_models = (list(range(8)) if text else []) if text_models is None else list(text_models)
        self.spec = [(0, o, 0) for o in range(orders + 1)] + [(1, t, 0) for t in text_models] + [(2, k, 0) for k in range(n_aux)] \
            + [(0, o, 1) for o in local_orders] + [(1, t, 1) for t in local_text] + [(2, k, 1) for k in local_aux] \
            + [(0, o, 2) for o in fast_orders] + [(2, k, 2) for k in fast_aux]
        self.names = [("", "local ", "recent ")[l] + (f"order {a}" if k == 0 else TEXT_NAMES[a] if k == 1 else f"side context {a}") for k, a, l in self.spec] \
            + ["match 1", "match 2", "bias"]
        self.limit_fast, self.n_feat, self.node_mixer = limit_fast, n_feat, node_mixer
        self.kw = dict(limit_g=limit_g, limit_l=limit_l, lr=lr, opt=opt, match=match, apm=apm, hbits_max=hbits_max, hbits_local=hbits_local)
        self.h, self.lib = None, _lib()

    def _build(self, train=None, n=None):
        """Table sizes from the contexts that occur in the training stream, or (train=None) from the number of symbols
        alone, which is what a decompressor knows before it has decoded anything."""
        kw, groups = self.kw, (self.nbits + 3) // 4
        n = int((train >= 0).sum()) if train is not None else int(n)
        hb = []
        for kind, arg, local in self.spec:
            if local:
                hb.append(kw["hbits_local"])
            elif kind == 0:
                d = (_distinct_contexts(train, arg) if arg <= 12 else n) if train is not None else min(float(self.V) ** arg, n)
                hb.append(int(np.clip(np.ceil(np.log2(max(d, 1) * (1 + 2.0 * (groups - 1)) * 1.4 + 16)), 8, kw["hbits_max"])))
            else:
                b = int(np.clip(np.ceil(np.log2(n * 0.6 * groups + 16)), 8, kw["hbits_max"]))
                hb.append(min(b, TEXT_CAP.get(arg, 99)) if kind == 1 and self.nbits <= 8 else b)
        self.hbits = hb
        k, a, l = (np.array(x, dtype=np.int32) for x in zip(*self.spec))
        lim = np.where(l == 2, self.limit_fast, 0).astype(np.int32)        # 0: the general limit of global or local models
        l = np.minimum(l, 1).astype(np.int32)
        self.h = self.lib.cm_new(self.nbits, len(self.spec), k, a, l, np.array(hb, dtype=np.int32), lim, kw["limit_g"], kw["limit_l"], kw["lr"],
                                 kw["match"][0], kw["match"][1], int(np.clip(np.ceil(np.log2(n + 16)) + 1, 12, 24)), int(kw["apm"]),
                                 self.n_feat, int(self.node_mixer))
        assert self.h, "cm_new failed"
        self.lib.cm_set_opt(self.h, {"sgd": 0, "adagrad": 1}[kw["opt"]])

    def set_inputs(self, keep):
        """Use only the inputs whose names are in `keep` (a set of names or indices); set before fitting."""
        mask = 0
        for i, nm in enumerate(self.names):
            if i in keep or nm in keep:
                mask |= 1 << i
        self._mask = mask
        if self.h:
            self.lib.cm_set_mask(self.h, mask)

    def _run(self, sym, aux, mode, feat=None):
        sym = np.ascontiguousarray(sym, dtype=np.int32)
        out = np.zeros(len(sym), dtype=np.float64)
        ap = fp = None
        if self.n_aux:
            aux = np.ascontiguousarray(aux, dtype=np.int64)
            assert aux.shape == (len(sym), self.n_aux)
            ap = aux.ctypes.data_as(ctypes.c_void_p)
        if self.n_feat:
            feat = np.ascontiguousarray(feat, dtype=np.float64)
            assert feat.shape == (len(sym), self.n_feat)
            fp = feat.ctypes.data_as(ctypes.c_void_p)
        self.lib.cm_run(self.h, sym, len(sym), ap, self.n_aux, fp, int(mode), out)
        return out

    def fit(self, train, aux=None, passes=1, delayed=False, feat=None):
        """One pass over the training streams, learning tables, calibration and mixer together. With delayed=True each
        stream is first predicted with the tables as they are (training calibration and mixer), then added to the tables.
        Returns the nats of every training symbol at the moment it was predicted."""
        train = np.asarray(train, dtype=np.int32)
        if self.h is None:
            self._build(train)
            if hasattr(self, "_mask"):
                self.lib.cm_set_mask(self.h, self._mask)
        if not delayed:
            for _ in range(passes):
                out = self._run(train, aux, 3, feat)
            return out
        out = np.zeros(len(train))
        cut = np.r_[np.flatnonzero(train < 0), len(train)]
        if cut[0] > 0:
            cut = np.r_[0, cut]
        for a, b in zip(cut[:-1], cut[1:]):
            ax = None if aux is None else aux[a:b]
            ft = None if feat is None else feat[a:b]
            out[a:b] = self._run(train[a:b], ax, 2, ft)         # predict the stream, train calibration and mixer
            self.lib.cm_rewind(self.h, int(b - a))
            self._run(train[a:b], ax, 5, ft)                    # then add it to the tables (no predictions needed)
        return out

    def score(self, sym, aux=None, learn=False, feat=None):
        return self._run(sym, aux, 3 if learn else 0, feat)

    # -- the predictor as a compressor (study 19)
    def _term(self, terminator):
        t = np.frombuffer(bytes(terminator), dtype=np.uint8).astype(np.int32) if isinstance(terminator, (bytes, bytearray)) else np.asarray(terminator, dtype=np.int32)
        return np.ascontiguousarray(t if len(t) else np.zeros(1, dtype=np.int32)), len(t)

    def compress(self, data, terminator=b"", delayed=False, step=0):
        """data: bytes or symbols (no boundaries). A stream ends after every occurrence of `terminator`. Starts from an
        empty model and learns as it codes. Returns bytes: 'CMX1', the number of symbols (8 bytes), the coded bits.
        step > 0: self.marks[k] = coded bytes after (k + 1) * step symbols (how the cost falls as it learns)."""
        assert self.h is None, "compress starts from a model that has not been fitted"
        sym = np.ascontiguousarray(np.frombuffer(bytes(data), dtype=np.uint8).astype(np.int32) if isinstance(data, (bytes, bytearray)) else data, dtype=np.int32)
        self._build(n=len(sym))
        t, tl = self._term(terminator)
        out = np.zeros(len(sym) * max(1, self.nbits // 4) + 1024, dtype=np.uint8)
        self.marks = np.zeros(len(sym) // step if step else 0, dtype=np.int64)
        mp = self.marks.ctypes.data_as(ctypes.c_void_p) if len(self.marks) else None
        k = self.lib.cm_compress(self.h, sym, len(sym), t, tl, int(delayed), out, len(out), int(step), mp)
        assert k >= 0, "output buffer too small"
        return b"CMX1" + int(len(sym)).to_bytes(8, "little") + out[:k].tobytes()

    def decompress(self, blob, terminator=b"", delayed=False):
        """The inverse of compress, on a model with the same settings that has not been fitted. Returns the symbols."""
        assert self.h is None and blob[:4] == b"CMX1"
        n = int.from_bytes(blob[4:12], "little")
        self._build(n=n)
        t, tl = self._term(terminator)
        buf = np.frombuffer(blob, dtype=np.uint8, offset=12)
        sym = np.zeros(n, dtype=np.int32)
        self.lib.cm_decompress(self.h, np.ascontiguousarray(buf), len(buf), n, t, tl, int(delayed), sym)
        return sym

    def next_dist(self, aux_row=None, feat_row=None):
        assert aux_row is None or len(aux_row) == self.n_aux, f"aux_row needs {self.n_aux} side contexts"
        assert feat_row is None or len(feat_row) == self.n_feat, f"feat_row needs {self.n_feat} numbers"
        out = np.zeros(self.V)
        ap = None if aux_row is None else np.ascontiguousarray(aux_row, dtype=np.int64).ctypes.data_as(ctypes.c_void_p)
        fp = None if feat_row is None else np.ascontiguousarray(feat_row, dtype=np.float64).ctypes.data_as(ctypes.c_void_p)
        self.lib.cm_next_dist(self.h, ap, fp, out)
        return out

    def generate(self, n, temperature=1.0, seed=1):
        out = np.zeros(n, dtype=np.int32)
        self.lib.cm_generate(self.h, n, out, float(temperature), int(seed))
        return out

    def memory_mb(self):
        return sum(64 * 2 ** b for b in self.hbits) / 2 ** 20

    def close(self):
        if self.h:
            self.lib.cm_free(self.h)
            self.h = None

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass
