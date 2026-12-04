"""Study 30: Python side of sx.c (BUSTLE's string language). Builds the engine once per content into the same cache
folder as xe.py, gives it Python's own case tables, encodes tasks as records and reads programs back."""
import ctypes
import hashlib
import os
import struct
import subprocess

import numpy as np

import bustle

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.environ.get("NNPS_BUILD") or os.path.join(os.path.expanduser("~"), ".cache", "nnps")
TCODE = {"S": 0, "I": 1, "B": 2}
TNAME = {0: "S", 1: "I", 2: "B"}


def _build():
    src = os.path.join(HERE, "sx.c")
    flags = ["-O2", "-shared", "-fPIC", "-std=gnu11"]
    h = hashlib.sha256(open(src, "rb").read() + " ".join(flags).encode()).hexdigest()[:12]
    so = os.path.join(BUILD, f"libsx_{h}.so")
    if not os.path.exists(so):
        os.makedirs(BUILD, exist_ok=True)
        tmp = f"{so}.{os.getpid()}.tmp"
        subprocess.check_call(["gcc", *flags, "-o", tmp, src], cwd=HERE)
        os.replace(tmp, so)
    return so


def encode(values):
    """a value on every example (a list of str, int or bool, one type) -> its record"""
    t = bustle.typ(values[0])
    units = [TCODE[t]]
    for v in values:
        if t == "S":
            cps = [ord(c) for c in v]
            if any(c > 0xFFFF for c in cps):
                raise ValueError("a character beyond 16 bits")
            units += [len(cps)] + cps
        else:
            units.append(int(v) & 0xFFFF)
    return struct.pack(f"<{len(units)}H", *units)


def decode(rec, nex):
    u = struct.unpack(f"<{len(rec) // 2}H", rec)
    t, p, out = TNAME[u[0]], 1, []
    for _ in range(nex):
        if t == "S":
            n = u[p]; out.append("".join(chr(c) for c in u[p + 1:p + 1 + n])); p += 1 + n
        else:
            x = u[p] - 0x10000 if u[p] >= 0x8000 else u[p]
            out.append(bool(x) if t == "B" else x); p += 1
    return t, out


_CASE = None


def case_tables():
    """lower, upper and title case of every code point below 65536 by Python's str methods (0xFFFF where the result
    is not one such character), and whether it is cased"""
    global _CASE
    if _CASE is None:
        low, up, tit = [(ctypes.c_uint16 * 65536)() for _ in range(3)]
        cased = (ctypes.c_uint8 * 65536)()
        for c in range(65536):
            ch = chr(c)
            for tab, s in ((low, ch.lower()), (up, ch.upper()), (tit, ch.title())):
                tab[c] = ord(s) if len(s) == 1 and ord(s) < 0xFFFF else 0xFFFF
            cased[c] = int(ch.isupper() or ch.islower() or ch.istitle())
        low[0x3A3] = 0xFFFF            # capital sigma: Python lowers it by its context (final sigma), so not by a table
        _CASE = (low, up, tit, cased)
    return _CASE


class Engine:
    def __init__(self):
        lib = ctypes.CDLL(_build())
        P, I, D, LL, F, I8, U8 = ctypes.POINTER, ctypes.c_int, ctypes.c_double, ctypes.c_longlong, ctypes.c_float, ctypes.c_int8, ctypes.c_uint8
        lib.sx_search.argtypes = [I, I, P(U8), P(I), P(U8), I, P(I), I, D, D, I, LL, D, I, I, P(U8), P(I), P(F), P(I8), I, I, I, P(LL), P(D)]
        lib.sx_value.argtypes = [I, P(I), P(I), P(I), P(U8), I]
        lib.sx_set_model.argtypes = [I, P(I), P(I), I, P(I), P(D), P(I), P(I), I, P(F)]
        lib.sx_set_case.argtypes = [P(ctypes.c_uint16)] * 3 + [P(U8)]
        lib.sx_set_max_values.argtypes = [LL]
        lib.sx_set_max_bytes.argtypes = [LL]
        lib.sx_set_max_len.argtypes = [I]
        lib.sx_set_op_weights.argtypes = [P(I)]
        lib.sx_set_leaf_weights.argtypes = [I, P(I)]
        lib.sx_unify.argtypes = [P(I), P(I), P(I)]
        lib.sx_set_split.argtypes = [I, I, I, I, I]
        lib.sx_set_unlabeled.argtypes = [I, I, I]
        lib.sx_history.argtypes = [P(D), P(I), P(I), P(I)]
        lib.sx_set_patience.argtypes = [I]
        lib.sx_set_topk.argtypes = [I]
        lib.sx_nfits.restype = I
        lib.sx_fit_info.argtypes = [I, P(I), P(I), P(I)]
        lib.sx_split_ids.argtypes = [P(I)]
        lib.sx_apply.argtypes = [I] + [ctypes.c_char_p] * 4 + [P(U8)]
        lib.sx_candidates.argtypes = [I, I, I, P(I), P(I), I]
        self.lib = lib
        self.nfeat = lib.sx_nfeat()
        low, up, tit, cased = case_tables()
        lib.sx_set_case(low, up, tit, cased)

    def apply(self, f, args):
        """one operation on one example in C: the value, or None on an error"""
        recs = [encode([a]) for a in args] + [b"\0\0"] * (4 - len(args))
        out = (ctypes.c_uint8 * 1024)()
        n = self.lib.sx_apply(f, *recs, out)
        return None if n == 0 else decode(bytes(out[:n]), 1)[1][0]

    def task_arrays(self, inputs, outputs, consts):
        """records of the constants (first, as CrossBeam adds them) and the inputs, and of the target; inputs may have
        more rows than outputs (the rest are inputs without outputs, see set_unlabeled)"""
        nex = len(inputs)
        recs = [encode([c] * nex) for c in consts] + [encode([row[k] for row in inputs]) for k in range(len(inputs[0]))]
        buf = b"".join(recs)
        vals = (ctypes.c_uint8 * max(1, len(buf))).from_buffer_copy(buf if buf else b"\0")
        vlen = (ctypes.c_int * max(1, len(recs)))(*[len(r) for r in recs])
        t = encode(list(outputs))
        tgt = (ctypes.c_uint8 * len(t)).from_buffer_copy(t)
        return nex, len(recs), vals, vlen, tgt, len(t)

    @staticmethod
    def _row_sig(row):
        """Compact syntactic shape signature per row to preserve distinguishing edge cases when capping to MAXEX=32."""
        sig = []
        for s in row:
            out, last = [], ""
            for ch in str(s):
                k = "A" if ch.isupper() else ("a" if ch.islower() else ("0" if ch.isdigit() else (" " if ch.isspace() else ch)))
                if k in ("A", "a", "0", " ") and k == last:
                    continue
                last = k
                out.append(k)
            sig.append("".join(out))
        return tuple(sig)

    @classmethod
    def select_unlabeled(cls, unlabeled, cap):
        """Deterministically pick up to cap diverse unlabeled rows (unique shape signatures first, then length/spread)."""
        if len(unlabeled) <= cap:
            return [list(u) for u in unlabeled]
        chosen, seen_idx, seen_sig = [], set(), set()
        # Pass 1: one representative per distinct shape signature
        for idx, row in enumerate(unlabeled):
            sg = cls._row_sig(row)
            if sg not in seen_sig:
                seen_sig.add(sg)
                seen_idx.add(idx)
                chosen.append(list(row))
                if len(chosen) == cap:
                    return chosen
        # Pass 2: extreme lengths (shortest and longest rows often expose delimiter/index bugs)
        by_len = sorted((i for i in range(len(unlabeled)) if i not in seen_idx),
                        key=lambda i: sum(len(str(x)) for x in unlabeled[i]))
        if by_len:
            for idx in (by_len[0], by_len[-1]):
                if idx not in seen_idx and len(chosen) < cap:
                    seen_idx.add(idx)
                    chosen.append(list(unlabeled[idx]))
        # Pass 3: evenly spaced remaining rows
        rem = [i for i in range(len(unlabeled)) if i not in seen_idx]
        need = cap - len(chosen)
        if need > 0 and rem:
            step = max(1, len(rem) / need)
            for k in range(need):
                idx = rem[min(len(rem) - 1, int(k * step))]
                if idx not in seen_idx:
                    seen_idx.add(idx)
                    chosen.append(list(unlabeled[idx]))
        return chosen

    def search(self, inputs, outputs, consts, time_limit=0.0, max_exec=0, model=False, wpen=1.0, zref=-2.0, pmax=8, maxb=64, perm=None,
               trace=None, unlabeled=None, cons_pen=0, piece_pen=0, top_k=None):
        """inputs: a row of input strings per example; outputs: the target per example; consts: the constants.
        trace: (positive values (list of value lists), cap, capneg, stride) for training rows.
        unlabeled: rows of inputs without outputs: every value must run on them, values that differ only there are
        kept apart, and fits whose outputs there have shapes unlike the targets' pay cons_pen (pieces of a split:
        piece_pen), in weight units times the share of such rows.
        top_k: optional integer (1..32); if given, temporarily sets sx_set_topk for this search and returns all
        behaviorally distinct fits in r['fits']."""
        unlabeled = [list(u) for u in (unlabeled or [])]
        if len(inputs) + len(unlabeled) > 32:
            unlabeled = self.select_unlabeled(unlabeled, 32 - len(inputs))
        if top_k is not None:
            self.lib.sx_set_topk(int(top_k))
        self.lib.sx_set_unlabeled(len(outputs) if unlabeled else 0, int(cons_pen), int(piece_pen))
        nex, nv, vals, vlen, tgt, tn = self.task_arrays([list(i) for i in inputs] + unlabeled, outputs, consts)
        out, cpu = (ctypes.c_longlong * 16)(), ctypes.c_double()
        pm = (ctypes.c_int * 22)(*(perm if perm is not None else range(22)))
        npos, posr, posn, tx, ty, cap, capneg, stride = 0, None, None, None, None, 0, 0, 1
        if trace is not None:
            pos, cap, capneg, stride = trace
            recs = [encode(p) for p in pos]
            b = b"".join(recs) or b"\0\0"
            posr = (ctypes.c_uint8 * len(b)).from_buffer_copy(b)
            posn = (ctypes.c_int * max(1, len(recs)))(*[len(r) for r in recs])
            npos = len(recs)
            tx = (ctypes.c_float * (cap * self.nfeat))()
            ty = (ctypes.c_int8 * cap)()
        self.lib.sx_search(nex, nv, vals, vlen, tgt, tn, pm, int(model), float(wpen), float(zref), int(pmax), int(max_exec), float(time_limit), int(maxb),
                           npos, posr, posn, tx, ty, cap, capneg, stride, out, ctypes.byref(cpu))
        r = {"found": bool(out[0]), "exec": int(out[1]), "values": int(out[2]), "stopped": bool(out[3]), "bucket": int(out[4]), "scored": int(out[6]),
             "error": {0: None, 1: "out of memory", 2: "bad arguments"}[int(out[8])], "cpu": cpu.value, "nstart": int(out[9]),
             "cap": {0: None, 1: "values", 2: "memory"}[int(out[10])]}
        hT, hW, hN, hI = (ctypes.c_double * 64)(), (ctypes.c_int * 64)(), (ctypes.c_int * 64)(), (ctypes.c_int * 4096)()
        nh = self.lib.sx_history(hT, hW, hN, hI)

        def joined(ids):
            parts = [self.program(int(i), nv, len(consts)) for i in ids]
            prog = parts[-1]
            for p in reversed(parts[:-1]):
                prog = (1, [p, prog])
            return prog
        r["history"] = [(hT[k], hW[k], joined([hI[k * 64 + i] for i in range(max(1, hN[k]))])) for k in range(nh)]
        if out[0] and out[11] > 0:                     # a split: Concatenate(p1, Concatenate(p2, ...))
            ids = (ctypes.c_int * 64)()
            k = self.lib.sx_split_ids(ids)
            parts = [self.program(int(ids[i]), nv, len(consts)) for i in range(k)]
            prog = parts[-1]
            for p in reversed(parts[:-1]):
                prog = (1, [p, prog])
            r["prog"], r["weight"], r["pieces"] = prog, int(out[12]), k
        else:
            r["prog"] = self.program(int(out[5]), nv, len(consts)) if out[0] else None
            r["weight"] = self.value(int(out[5]), nex)[2] if out[0] else None
            r["pieces"] = 0
        nf = self.lib.sx_nfits()
        fits = []
        for fi in range(nf):
            fw, fnp = ctypes.c_int(), ctypes.c_int()
            fids = (ctypes.c_int * 64)()
            m = self.lib.sx_fit_info(fi, ctypes.byref(fw), ctypes.byref(fnp), fids)
            if m > 0:
                prog_f = joined([fids[i] for i in range(m)]) if fnp.value > 0 else self.program(int(fids[0]), nv, len(consts))
                fits.append({"prog": prog_f, "weight": fw.value, "pieces": fnp.value})
        r["fits"] = fits
        if top_k is not None:
            self.lib.sx_set_topk(1)
        if trace is not None:
            n = int(out[7])
            r["X"] = np.frombuffer(tx, dtype=np.float32, count=n * self.nfeat).reshape(n, self.nfeat).copy()
            r["y"] = np.frombuffer(ty, dtype=np.int8, count=n).copy()
        return r

    # ---------------------------------------------------------------- hooks (study 30 ran with all of them at default)
    def set_max_len(self, n=100):
        """the small-value filter: strings shorter than n, integers within +-(n - 1) (BUSTLE: 100; up to 2048)"""
        if self.lib.sx_set_max_len(int(n)):
            raise ValueError("max_len: 2 .. 2048")
        bustle.MAX_STR = int(n)

    def set_op_weights(self, w=None):
        """{operation name: weight}: 1 is CrossBeam's, larger comes later, 0 leaves it out; None: all 1"""
        if w is None:
            self.lib.sx_set_op_weights(None)
            return
        names = [o[0] for o in bustle.OPS]
        bad = set(w) - set(names)
        if bad:
            raise ValueError(f"unknown operations: {sorted(bad)}")
        self.lib.sx_set_op_weights((ctypes.c_int * 22)(*[int(w.get(n, 1)) for n in names]))

    def set_leaf_weights(self, w=None):
        """weights of the leaf values in search order (constants, inputs, then seeds); None: all 1"""
        if not w:
            self.lib.sx_set_leaf_weights(0, None)
            return
        self.lib.sx_set_leaf_weights(len(w), (ctypes.c_int * len(w))(*[int(x) for x in w]))

    def set_split(self, on=True, minb=3, maxp=8, maxw=60, maxs=200000):
        """split the target into pieces that stored values produce, after each bucket (off: study 30's search)"""
        self.lib.sx_set_split(int(on), int(minb), int(maxp), int(maxw), int(maxs))

    def set_patience(self, p=0):
        """stop p buckets after the held fit last improved (0: only when no lighter program can come)"""
        self.lib.sx_set_patience(int(p))

    def set_topk(self, k=1):
        """collect up to k behaviorally distinct fits (1..32; 1 reproduces study 30/31 single-fit behavior)"""
        self.lib.sx_set_topk(int(k))

    def unify(self):
        """after a search: the lightest If(c, a, b) built from stored values that fit parts of the examples, as
        (weight, cond id, then id, else id), or None"""
        c, a, b = ctypes.c_int(), ctypes.c_int(), ctypes.c_int()
        w = self.lib.sx_unify(ctypes.byref(c), ctypes.byref(a), ctypes.byref(b))
        return (w, c.value, a.value, b.value) if w else None

    def candidates(self, t, wmin, wmax, cap=2000000):
        """ids and weights of stored values of type t ('S', 'I', 'B') and weight wmin..wmax that differ between examples"""
        ids, ws = (ctypes.c_int * cap)(), (ctypes.c_int * cap)()
        m = self.lib.sx_candidates(TCODE[t], wmin, wmax, ids, ws, cap)
        return list(ids[:m]), list(ws[:m])

    def value(self, vid, nex):
        op, w = ctypes.c_int(), ctypes.c_int()
        args = (ctypes.c_int * 4)()
        buf = (ctypes.c_uint8 * 262144)()
        n = self.lib.sx_value(vid, ctypes.byref(op), args, ctypes.byref(w), buf, 262144)
        return op.value, list(args), w.value, decode(bytes(buf[:n]), nex)

    def program(self, vid, nvals, nconst, nex=1):
        """the expression tree of a stored value: ('const', k), ('in', k) or (op, [children])"""
        op, args, _, _ = self.value(vid, nex)
        if op < 0:
            k = -1 - op
            return ("const", k) if k < nconst else ("in", k - nconst)
        return (op, [self.program(a, nvals, nconst, nex) for a in args[:len(bustle.OPS[op][1])]])

    def set_model(self, booster):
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
                i = len(feat)
                feat.append(nd["split_feature"]); thr.append(nd["threshold"]); left.append(0); right.append(0)
                left[i] = walk(nd["left_child"]); right[i] = walk(nd["right_child"])
                return i
            root.append(walk(tr["tree_structure"]))
        A = lambda xs, t: (t * max(len(xs), 1))(*xs)
        self.lib.sx_set_model(len(root), A(root, ctypes.c_int), A(leafoff, ctypes.c_int), len(feat), A(feat, ctypes.c_int), A(thr, ctypes.c_double),
                              A(left, ctypes.c_int), A(right, ctypes.c_int), len(leaf), A(leaf, ctypes.c_float))
