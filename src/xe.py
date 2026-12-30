"""Python side of xe.c (study 28): the search of studies 25-27 for any vocabulary.

  E = xe.Engine(V)                  V: a vocabulary module (voc_il, voc_st, voc_bv, voc_dc)
  E.exact(task, maxd)               a shortest program of at most maxd lines, or None (certifies a task's length)
  E.search(task, cost, model, ...)  bottom-up search ordered by cost, with the value scorer or without
  E.trace(task, ...)                features and labels of new values (training the scorer)
  E.set_mode(features, fn, sel)     "pool" every generated relation, "gen" the selected ones, "uni" the universal
  E.set_model(booster)              a LightGBM booster written into C arrays
"""
import ctypes
import hashlib
import os
import subprocess

import numpy as np

import vocab

HERE = os.path.dirname(os.path.abspath(__file__))
MAXEX, CRASH = 24, -2
LK = ["equal", "same length", "same multiset", "set within", "set contains", "prefix of", "has prefix", "suffix of", "has suffix",
      "aligned share", "part of", "contains", "occurs in", "is length of"]
NK = ["contains", "length is", "equal", "smaller", "larger", "bits within", "bits contain", "equal bits"]


BUILD = os.environ.get("NNPS_BUILD") or os.path.join(os.path.expanduser("~"), ".cache", "nnps")


def build(name, reentrant=False, long_programs=False):
    """The compiled engine for a vocabulary: built once per content of xe.c, the vocabulary header and the flags,
    into a cache folder (NNPS_BUILD, else ~/.cache/nnps), never next to the source."""
    src, dom = os.path.join(HERE, "xe.c"), os.path.join(HERE, f"dom_{name}.h")
    flags = ["-O2", "-pthread", "-shared", "-fPIC", "-std=gnu11", f"-DDOM=\"dom_{name}.h\""] + (["-DXE_REENTRANT"] if reentrant else []) + (["-DXE_LONG"] if long_programs else [])
    h = hashlib.sha256(open(src, "rb").read() + open(dom, "rb").read() + " ".join(flags).encode()).hexdigest()[:12]
    so = os.path.join(BUILD, f"libxe_{name}{'_r' if reentrant else ''}_{h}.so")
    if not os.path.exists(so):
        os.makedirs(BUILD, exist_ok=True)
        # built under a private name and renamed into place: two processes building at once cannot leave a
        # half-written file
        tmp = f"{so}.{os.getpid()}.tmp"
        subprocess.check_call(["gcc", *flags, "-I", HERE, "-o", tmp, src, "-lm"], cwd=HERE)
        os.replace(tmp, so)
    return so


class Engine:
    def __init__(self, V, reentrant=False, long_programs=False):
        """reentrant: the build in which each thread has its own context (xe_new / xe_use / xe_free); a thread that
        never sets one gets its own on first use, so searches can run in several threads at once."""
        self.V, self.reentrant = V, reentrant
        self.long_programs = bool(long_programs)
        self._multi_active = False
        self._partner = False
        self._partner_projection = True
        E, M = V.ELEM, V.MAXLEN

        class Cell(ctypes.Structure):
            _fields_ = [("len", E), ("v", E * M)]
        self.Cell = Cell
        lib = ctypes.CDLL(build(V.NAME, reentrant, long_programs))
        P, I, D, LL, F, I8 = ctypes.POINTER, ctypes.c_int, ctypes.c_double, ctypes.c_longlong, ctypes.c_float, ctypes.c_int8
        lib.xe_apply.argtypes = [I, P(Cell), P(Cell), P(Cell)]
        lib.xe_dom_setup.argtypes = [ctypes.c_long, ctypes.c_long]
        lib.xe_exact.argtypes = [I, P(I8), P(Cell), I, P(Cell), I, I, I, I, LL, D, P(I), P(LL), P(D)]
        lib.xe_search.argtypes = [I, P(I8), P(Cell), I, P(Cell), I, I, P(I), I, D, D, I, LL, D, P(I),
                                  I, P(Cell), P(I8), P(F), P(I8), I, I, I, P(LL), P(D)]
        lib.xe_set_model.argtypes = [I, P(I), P(I), I, P(I), P(D), P(I), P(I), I, P(F), D]
        lib.xe_set_mode.argtypes = [I, I, I, P(I)]
        lib.xe_rel_cells.argtypes = [I, P(Cell), I, P(F), P(F)]
        lib.xe_rel_one_cells.argtypes = [I, P(Cell), P(F)]
        lib.xe_set_lazy.argtypes = [I]
        lib.xe_new.restype = ctypes.c_void_p
        lib.xe_use.argtypes = [ctypes.c_void_p]
        lib.xe_free.argtypes = [ctypes.c_void_p]
        lib.xe_set_alt.argtypes = [I]
        lib.xe_set_pairfilter.argtypes = [I]
        lib.xe_set_dupl.argtypes = [I]
        lib.xe_set_max_values.argtypes = [LL]
        lib.xe_set_multitarget.argtypes = [P(Cell), P(I), I, I, I]
        lib.xe_set_multitarget.restype = I
        lib.xe_set_partner.argtypes = [I]
        lib.xe_set_partner_projection.argtypes = [I]
        lib.xe_set_partner_projection.restype = None
        lib.xe_set_trace_cells.argtypes = [ctypes.c_void_p]
        lib.xe_record_offset.restype = ctypes.c_size_t
        lib.xe_score.argtypes = [P(F)]
        lib.xe_score.restype = D
        lib.xe_pool_layout.argtypes = [P(I)] * 6
        self.lib = lib
        assert lib.xe_nfun() == len(V.FUNCS) and lib.xe_cellsize() == ctypes.sizeof(Cell)
        rt, t0, t1, cm = [(I8 * len(V.FUNCS))() for _ in range(4)]
        lib.xe_types(rt, t0, t1, cm)
        T = {"L": 0, "I": 1}
        for f, (name, args, ret, _) in enumerate(V.FUNCS):
            assert rt[f] == T[ret] and t0[f] == T[args[0]] and t1[f] == (T[args[1]] if len(args) > 1 else -1), (V.NAME, name)
        self.npool = lib.xe_pool_size()
        self.nuni = lib.xe_universal_size()
        lib.xe_dom_setup(*V.DOM_SETUP)
        self.mode = ("pool", True, [])

    # ------------------------------------------------------------------ cells
    def cell(self, v, typ):
        c = self.Cell()
        if v is None:
            c.len = CRASH
            return c
        if typ == "L":
            codes = self.V.to_codes(v)
            assert len(codes) <= self.V.MAXLEN, (v, self.V.MAXLEN)
            c.len = len(codes)
            for i, a in enumerate(codes):
                c.v[i] = a
        else:
            c.len = 1
            c.v[0] = v
        return c

    def uncell(self, c, typ):
        if c.len == CRASH:
            return None
        return self.V.from_codes([c.v[i] for i in range(c.len)]) if typ == "L" else c.v[0]

    def apply(self, f, args):
        """One function through the C interpreter (parity check)."""
        V = self.V
        a = self.cell(args[0], V.FUNCS[f][1][0])
        b = self.cell(args[1], V.FUNCS[f][1][1]) if len(args) > 1 else self.Cell()
        o = self.Cell()
        ok = self.lib.xe_apply(f, ctypes.byref(a), ctypes.byref(b), ctypes.byref(o))
        return self.uncell(o, V.FUNCS[f][2]) if ok else None

    def arrays(self, task, fresh=None):
        ins = list(task["ins"]) + [x for x, _ in (fresh or [])]
        outs = list(task["outs"]) + [y for _, y in (fresh or [])]
        nex, nin = len(ins), len(task["sig"])
        assert nex <= MAXEX
        types = (ctypes.c_int8 * nin)(*[0 if t == "L" else 1 for t in task["sig"]])
        cells = (self.Cell * (nin * nex))()
        for j in range(nin):
            for e in range(nex):
                cells[j * nex + e] = self.cell(ins[e][j], task["sig"][j])
        tgt = (self.Cell * nex)()
        for e in range(nex):
            tgt[e] = self.cell(outs[e], task["out_type"])
        return nin, types, cells, 0 if task["out_type"] == "L" else 1, tgt, nex

    @staticmethod
    def _result(out, cpu, extra=()):
        n = int(out[0])
        prog = []
        for i in range(n):
            f, a, b = (int(out[8 + 3 * i + j]) for j in range(3))
            prog.append((f, (a,) if b < 0 else (a, b)))
        r = {"lines": n or None, "prog": prog or None, "exec": int(out[1]), "exec_fit": int(out[2]) if n else None, "stopped": bool(out[5]),
             "values": int(out[6]), "done": int(out[7]), "cpu": float(cpu)}
        for k, i in extra:
            r[k] = int(out[i])
        return r

    def _perm(self, perm):
        nf = len(self.V.FUNCS)
        return (ctypes.c_int * nf)(*(perm if perm is not None else range(nf)))

    # ------------------------------------------------------------------ searches
    def exact(self, task, maxd, fresh=None, count=False, max_exec=0, time_limit=0.0, perm=None):
        nin, types, cells, tt, tgt, nex = self.arrays(task, fresh)
        out, cpu = (ctypes.c_longlong * 64)(), ctypes.c_double()
        self.lib.xe_exact(nin, types, cells, tt, tgt, nex, len(task["ins"]), maxd, int(count), int(max_exec), float(time_limit), self._perm(perm), out, ctypes.byref(cpu))
        return self._result(out, cpu.value, (("distinct", 3), ("ref_seen", 4)) if count else ())

    def _costs(self, cost):
        nf = len(self.V.FUNCS)
        return (ctypes.c_int * nf)(*([int(c) for c in cost] if cost is not None else [1] * nf))

    def search(self, task, cost=None, model=False, wpen=1.0, zref=-2.0, pmax=8, maxl=6, max_exec=0, time_limit=0.0, perm=None):
        if self.long_programs and not 1 <= maxl <= 8:
            raise ValueError("opt-in long search supports 1–8 lines")
        nin, types, cells, tt, tgt, nex = self.arrays(task)
        out, cpu = (ctypes.c_longlong * 64)(), ctypes.c_double()
        self._restore_partner_options()
        self.lib.xe_search(nin, types, cells, tt, tgt, nex, maxl, self._costs(cost), int(model), float(wpen), float(zref), int(pmax), int(max_exec),
                           float(time_limit), self._perm(perm), 0, None, None, None, None, 0, 0, 1, out, ctypes.byref(cpu))
        r = self._result(out, cpu.value)
        r["scored"] = int(out[40])
        r["pairs"], r["rejected"] = int(out[42]), int(out[43])        # argument pairs looked at; candidates with too many lines
        r["cheaper_dropped"], r["fast_skipped"], r["ran_out"], r["room_skipped"] = int(out[50]), int(out[51]), bool(out[52]), int(out[53])
        r["copies"], r["switches"] = int(out[54]), int(out[55])
        r["error"] = {0: None, 1: "out of memory", 2: "bad arguments"}[int(out[56])]
        r["value_cap_hit"], r["partner_hits"] = bool(out[57]), int(out[58])
        r["projection_checks"], r["projection_rejections"] = int(out[59]), int(out[60])
        if self._multi_active: r["multi_hit"] = int(out[61]) - 1
        return r

    def search_multitarget(self, task, targets, suffix_lengths, total_max=8, **kwargs):
        """One actual native prefix search for many exact example targets.
        targets are supplied in strictly increasing native-cell byte order;
        result.multi_hit is the original caller index, or -1 for no hit/direct
        partner. Suffix semantics must be checked by the caller independently.
        This does not certify shortest programs or completeness.
        """
        if not self.long_programs:
            raise ValueError("multitarget requires opt-in long_programs build")
        if self._multi_active:
            raise RuntimeError("nested multi-target search")
        if kwargs.get("model", False):
            raise ValueError("multi-target search does not enable learned or alternating ranking")
        nex = len(task["ins"])
        if not 1 <= len(targets) <= 32768 or len(targets) != len(suffix_lengths):
            raise ValueError("target length")
        tuples = []
        for i, (values, n) in enumerate(zip(targets, suffix_lengths)):
            if len(values) != nex or type(n) is not int or not 0 <= n < total_max:
                raise ValueError("target domain")
            row = (self.Cell * nex)(*[self.cell(v, task["out_type"]) for v in values])
            tuples.append((bytes(row), n, i, row))
        tuples.sort(key=lambda t:(t[0],t[1],t[2]))
        unique = []
        for x in tuples:
            if not unique or x[0] != unique[-1][0]:
                unique.append(x)
        rows = (self.Cell * (len(unique)*nex))()
        for i, x in enumerate(unique):
            for j in range(nex): rows[i*nex+j] = x[3][j]
        lengths = (ctypes.c_int * len(unique))(*[x[1] for x in unique])
        if not self.lib.xe_set_multitarget(rows,lengths,len(unique),nex,total_max):
            raise ValueError("native target domain")
        self._multi_active = True
        try:
            r = self.search(task, **kwargs)
            i = r["multi_hit"]
            if i >= 0: r["multi_hit"] = unique[i][2]
            return r
        finally:
            self.lib.xe_set_multitarget(None,None,0,0,0)
            self._multi_active = False

    def width(self):
        return self.lib.xe_width()

    def trace(self, task, maxl=6, max_exec=300000, cap=600, capneg=200, stride=37, model=False, wpen=1.0, zref=-2.0, pmax=8, perm=None,
              with_values=False):
        """Features and labels of the new values of one search: 1 for a value equal to a line of the reference
        program (not the last), else 0 (every stride-th, at most capneg)."""
        V = self.V
        nin, types, cells, tt, tgt, nex = self.arrays(task)
        env = [vocab.run(V, task["prog"], task["sig"], ins) for ins in task["ins"]]
        n_in = len(task["sig"])
        pos = []
        for k in range(len(task["prog"]) - 1):
            typ = V.FUNCS[task["prog"][k][0]][2]
            pos.append(([e[n_in + k] for e in env], typ))
        pc = (self.Cell * max(1, len(pos) * nex))()
        pt = (ctypes.c_int8 * max(1, len(pos)))()
        for k, (vals, typ) in enumerate(pos):
            pt[k] = 0 if typ == "L" else 1
            for e in range(nex):
                pc[k * nex + e] = self.cell(vals[e], typ)
        W = self.width()
        X = (ctypes.c_float * (cap * W))()
        Y = (ctypes.c_int8 * cap)()
        out, cpu = (ctypes.c_longlong * 64)(), ctypes.c_double()
        want_cells = with_values
        if want_cells:
            off = self.lib.xe_record_offset()
            rs = off + nex * ctypes.sizeof(self.Cell)
            buf = (ctypes.c_uint8 * (cap * rs))()
            self.lib.xe_set_trace_cells(buf)
        self._restore_partner_options()
        self.lib.xe_search(nin, types, cells, tt, tgt, nex, maxl, self._costs(None), int(model), float(wpen), float(zref), int(pmax), int(max_exec), 0.0,
                           self._perm(perm), len(pos), pc, pt, X, Y, cap, capneg, stride, out, ctypes.byref(cpu))
        n = int(out[41])
        res = (np.frombuffer(X, dtype=np.float32, count=n * W).reshape(n, W).copy(), np.frombuffer(Y, dtype=np.int8, count=n).copy(),
               self._result(out, cpu.value))
        if not want_cells:
            return res
        self.lib.xe_set_trace_cells(None)
        vals = []
        raw = bytes(buf)
        for k in range(n):
            rec = raw[k * rs:(k + 1) * rs]
            typ = "L" if rec[0] == 0 else "I"
            cs = [self.Cell.from_buffer_copy(rec, off + e * ctypes.sizeof(self.Cell)) for e in range(nex)]
            vals.append((typ, [tuple(c.v[:c.len]) if typ == "L" else c.v[0] for c in cs]))
        return res + (vals,)

    # ------------------------------------------------------------------ features and scorer
    def set_mode(self, features="pool", fn=True, sel=()):
        m = {"pool": 1, "gen": 2, "uni": 3}[features]
        sel = list(sel)
        self.lib.xe_set_mode(m, int(fn), len(sel), (ctypes.c_int * max(1, len(sel)))(*sel))
        self.mode = (features, fn, sel)

    def layout(self):
        n = self.npool
        ns = ctypes.c_int()
        sf, st, sn = [(ctypes.c_int * 128)() for _ in range(3)]
        rs, rk = (ctypes.c_int * n)(), (ctypes.c_int * n)()
        self.lib.xe_pool_layout(ctypes.byref(ns), sf, st, sn, rs, rk)
        return [(sf[i], st[i], sn[i]) for i in range(ns.value)], list(rs), list(rk)

    def pool_names(self):
        slots, rs, rk = self.layout()
        names = self.V.NAMES
        out = []
        for j in range(self.npool):
            f, st, need = slots[rs[j]]
            slot = (f"target [{'list' if st == 0 else 'number'}]" if f < 0 else f"{names[f]}(target)")
            out.append(f"value {LK[rk[j]] if st == 0 else NK[rk[j]]} {slot}")
        return out

    def universal_names(self):
        kinds = [f"seq-slot {k}" for k in LK] + [f"num-slot {k}" for k in NK]
        out = []
        for k in kinds:
            out += [f"{k}: target", f"{k}: max over functions", f"{k}: mean over functions"]
        return out + ["value type", "target type", "arguments of the function"]

    def rel(self, value, typ, task, fn=-1):
        """Every relation and the universal features of a value (its values on the task's examples), for checks."""
        nin, types, cells, tt, tgt, nex = self.arrays(task)
        self._restore_partner_options()
        self.lib.xe_search(nin, types, cells, tt, tgt, nex, 6, None, 0, 0.0, 0.0, 0, 1, 0.0, self._perm(None),
                           0, None, None, None, None, 0, 0, 1, (ctypes.c_longlong * 64)(), ctypes.byref(ctypes.c_double()))
        v = (self.Cell * nex)(*[self.cell(x, typ) for x in value])
        p, u = (ctypes.c_float * self.npool)(), (ctypes.c_float * self.nuni)()
        self.lib.xe_rel_cells(0 if typ == "L" else 1, v, fn, p, u)
        return np.array(list(p), dtype=np.float32), np.array(list(u), dtype=np.float32)

    def rel_values(self, values, task):
        """The universal features of several values (each a pair: its values on the examples, its type), with one
        setup of the task (study 29's t0 model)."""
        nin, types, cells, tt, tgt, nex = self.arrays(task)
        self._restore_partner_options()
        self.lib.xe_search(nin, types, cells, tt, tgt, nex, 6, None, 0, 0.0, 0.0, 0, 1, 0.0, self._perm(None),
                           0, None, None, None, None, 0, 0, 1, (ctypes.c_longlong * 64)(), ctypes.byref(ctypes.c_double()))
        out = []
        for value, typ in values:
            v = (self.Cell * nex)(*[self.cell(x, typ) for x in value])
            p, u = (ctypes.c_float * self.npool)(), (ctypes.c_float * self.nuni)()
            self.lib.xe_rel_cells(0 if typ == "L" else 1, v, -1, p, u)
            out.append(np.array(list(u), dtype=np.float32))
        return out

    def rel_one(self, value, typ, task):
        """Every relation computed one by one (the path of the selected relations), for the check."""
        self.rel(value, typ, task)
        v = (self.Cell * len(task["ins"]))(*[self.cell(x, typ) for x in value])
        p = (ctypes.c_float * self.npool)()
        self.lib.xe_rel_one_cells(0 if typ == "L" else 1, v, p)
        return np.array(list(p), dtype=np.float32)

    def new_context(self):
        """A fresh context (reentrant build): scorer, mode and settings start at their defaults."""
        return self.lib.xe_new()

    def use_context(self, c):
        """The calling thread works in context c from now on."""
        self.lib.xe_use(c)

    def free_context(self, c):
        self.lib.xe_free(c)

    def _restore_partner_options(self):
        # CDLL shares globals between ordinary Engines using the same build.
        # Reentrant builds instead own these settings in each native context.
        if not self.reentrant:
            self.lib.xe_set_partner(int(self._partner))
            self.lib.xe_set_partner_projection(int(self._partner_projection))

    def set_partner(self, on):
        """Enable exact inverse lookup in bit-vector searches (off by default)."""
        self._partner = bool(on)
        self.lib.xe_set_partner(int(on))

    def set_partner_projection(self, on):
        """Filter impossible b64 partners before exact lookup (on by default)."""
        self._partner_projection = bool(on)
        self.lib.xe_set_partner_projection(int(on))

    def set_dupl(self, on):
        """Study 29: keep a second copy of a value found again with fewer lines (off: study 28's store)."""
        self.lib.xe_set_dupl(int(on))

    def set_alt(self, on):
        """Study 29: alternate the plain and the scored order in CPU slices over one store (needs a scorer)."""
        self.lib.xe_set_alt(int(on))

    def set_lazy(self, on):
        """Universal features: compute only the comparison kinds the loaded trees read (speed only)."""
        self.lib.xe_set_lazy(int(on))

    def set_model(self, booster, fixed=None):
        """fixed: {feature index: value} for features that are constant in every search (study 29: the vocabulary
        label); their splits are resolved here, so the engine never reads them."""
        self.load_model(self.prepare_model(booster, fixed))

    def load_model(self, args):
        self.lib.xe_set_model(*args)

    def prepare_model(self, booster, fixed=None):
        """The arrays xe_set_model takes (parsing a model takes long; study 29 keeps them)."""
        fixed = fixed or {}
        dump = booster.dump_model()
        feat, thr, left, right, leaf, root, leafoff = [], [], [], [], [], [], []
        for tr in dump["tree_info"]:
            base_l = len(leaf)
            leafoff.append(base_l)

            def walk(nd):
                if "split_feature" not in nd:
                    k = len(leaf) - base_l
                    leaf.append(nd["leaf_value"])
                    return ~k
                assert nd["decision_type"] == "<="
                if nd["split_feature"] in fixed:
                    return walk(nd["left_child"] if fixed[nd["split_feature"]] <= nd["threshold"] else nd["right_child"])
                i = len(feat)
                feat.append(nd["split_feature"]); thr.append(nd["threshold"]); left.append(0); right.append(0)
                left[i] = walk(nd["left_child"])
                right[i] = walk(nd["right_child"])
                return i
            root.append(walk(tr["tree_structure"]))
        A = lambda xs, t: (t * max(len(xs), 1))(*xs)
        return (len(root), A(root, ctypes.c_int), A(leafoff, ctypes.c_int), len(feat), A(feat, ctypes.c_int), A(thr, ctypes.c_double),
                A(left, ctypes.c_int), A(right, ctypes.c_int), len(leaf), A(leaf, ctypes.c_float), 0.0)

    def score(self, x):
        x = np.ascontiguousarray(x, dtype=np.float32)
        return self.lib.xe_score(x.ctypes.data_as(ctypes.POINTER(ctypes.c_float)))
