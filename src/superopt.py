"""A superoptimizer prototype: the shortest straight-line program of 64-bit machine operations equal to a
specification on EVERY input, found by the study 29 engine (xe.c, vocabulary voc_b64) on examples and proved by Z3,
with counterexamples fed back (counterexample-guided inductive synthesis, CEGIS; Solar-Lezama et al., 2006).

    python3 superopt.py run [time=60] [partner=0] [seed=0] [only=P1,P9]   the tasks below -> results/superopt.json
    python3 superopt.py show                                              the stored results

A task is a specification written as a formula (a Python function and the same formula over Z3 bit-vectors, kept
equal by test_superopt.py). The loop: draw 5 inputs from voc_b64's mix; search the shortest program that fits the
specification's outputs on the inputs (up to the engine's limit of 8 variables: 7 lines for one input, 6 for two);
ask Z3 for inputs where the program and the specification differ; if there are some, add up to two and search again; if
Z3 proves there is none, the program is correct for all 2^64 (or 2^128) inputs. The search goes by number of
lines (a line used twice counted once), so a proved program is the shortest the search finds in its order; it keeps
one derivation per value, so this is not a proof that no shorter program exists. With partner lookup (xe_set_partner:
a value a and a stored b with XOR, ADD or SUB(a, b) = the target finish at once) it is faster and its programs can be
longer; a second CEGIS pass with the plain search limited to fewer lines then shrinks them.

The tasks follow the bit-manipulation benchmarks of Gulwani et al. (PLDI 2011, from Warren's Hacker's Delight),
moved to 64 bits; the formulas are written here, and tasks that need more than two inputs, division or loops are
left out. Three longer ones (parity, population count, round up to a power of two) need more lines than the engine
allows and are kept to show where it stops.
"""
import json
import os
import random
import sys
import time
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import voc_b64 as V  # noqa: E402

s64, u = V.s64, V.u
RES = os.path.join(HERE, "..", "results")


def _tasks():
    import z3
    k = lambda v, x: z3.BitVecVal(v, x.sort())            # constants in x's context
    b = lambda c, x: z3.If(c, k(1, x), k(0, x))
    LShR = z3.LShR

    def nlz(x):                        # leading zeros, Python
        x = u(x)
        return 64 - x.bit_length()

    def par(x):
        return bin(u(x)).count("1") & 1

    def zpar(x):
        r = k(0, x)
        for i in range(64):
            r = r ^ (LShR(x, i) & 1)
        return r

    def zpop(x):
        r = k(0, x)
        for i in range(64):
            r = r + (LShR(x, i) & 1)
        return r

    def rup(x):                        # least power of two >= x (unsigned); 0 for 0 and above 2^63
        x = u(x)
        if x == 0 or x > 1 << 63:
            return 0
        return s64(1 << (x - 1).bit_length())

    def zrup(x):
        r = k(0, x)
        for i in range(63, -1, -1):    # the least 2^i >= x
            r = z3.If(z3.ULE(x, k(1 << i, x)), k(1 << i, x), r)
        return z3.If(x == 0, k(0, x), r)

    T = [
        ("P1", "turn off the rightmost 1 bit", 1, lambda x: s64(x & (x - 1)), lambda x: x & (x - 1)),
        ("P2", "zero exactly when x has the form 2^n - 1 (unsigned)", 1, lambda x: s64(x & (x + 1)), lambda x: x & (x + 1)),
        ("P3", "isolate the rightmost 1 bit", 1, lambda x: s64(x & -x), lambda x: x & -x),
        ("P4", "mask of the rightmost 1 bit and the trailing zeros", 1, lambda x: s64(x ^ (x - 1)), lambda x: x ^ (x - 1)),
        ("P5", "right-propagate the rightmost 1 bit", 1, lambda x: s64(x | (x - 1)), lambda x: x | (x - 1)),
        ("P6", "turn on the rightmost 0 bit", 1, lambda x: s64(x | (x + 1)), lambda x: x | (x + 1)),
        ("P7", "isolate the rightmost 0 bit", 1, lambda x: s64(~x & (x + 1)), lambda x: ~x & (x + 1)),
        ("P8", "mask of the trailing zeros", 1, lambda x: s64(~x & (x - 1)), lambda x: ~x & (x - 1)),
        ("P9", "absolute value (signed; |-2^63| wraps)", 1, lambda x: s64(abs(x)), lambda x: z3.If(x < 0, -x, x)),
        ("P10", "1 if nlz(x) == nlz(y), else 0", 2, lambda x, y: int(nlz(x) == nlz(y)), lambda x, y: b(z3.ULE(x ^ y, x & y), x)),
        ("P11", "1 if nlz(x) < nlz(y), else 0", 2, lambda x, y: int(nlz(x) < nlz(y)), lambda x, y: b(z3.UGT(x & ~y, y), x)),
        ("P12", "1 if nlz(x) <= nlz(y), else 0", 2, lambda x, y: int(nlz(x) <= nlz(y)), lambda x, y: b(z3.ULE(y & ~x, x), x)),
        ("P13", "sign: -1, 0 or 1", 1, lambda x: (x > 0) - (x < 0), lambda x: z3.If(x > 0, k(1, x), z3.If(x < 0, k(-1, x), k(0, x)))),
        ("P14", "floor of the unsigned average, without overflow", 2, lambda x, y: s64((u(x) + u(y)) >> 1),
         lambda x, y: z3.Extract(64, 1, z3.ZeroExt(1, x) + z3.ZeroExt(1, y))),
        ("P15", "ceiling of the unsigned average, without overflow", 2, lambda x, y: s64((u(x) + u(y) + 1) >> 1),
         lambda x, y: z3.Extract(64, 1, z3.ZeroExt(1, x) + z3.ZeroExt(1, y) + 1)),
        ("P16", "maximum (signed)", 2, lambda x, y: max(x, y), lambda x, y: z3.If(x > y, x, y)),
        ("P17", "turn off the rightmost run of 1 bits", 1, lambda x: s64(((x | (x - 1)) + 1) & x), lambda x: ((x | (x - 1)) + 1) & x),
        ("P18", "1 if x is a power of two, else 0", 1, lambda x: int(x != 0 and s64(x & (x - 1)) == 0),
         lambda x: b(z3.And(x != 0, x & (x - 1) == 0), x)),
        ("Q1", "difference or zero (unsigned): x - y if x >= y, else 0", 2, lambda x, y: s64(x - y) if u(x) >= u(y) else 0,
         lambda x, y: z3.If(z3.UGE(x, y), x - y, k(0, x))),
        ("Q2", "compare (signed): 1, 0 or -1", 2, lambda x, y: (x > y) - (x < y), lambda x, y: z3.If(x > y, k(1, x), z3.If(x < y, k(-1, x), k(0, x)))),
        ("Q3", "minimum (unsigned)", 2, lambda x, y: s64(min(u(x), u(y))), lambda x, y: z3.If(z3.ULT(x, y), x, y)),
        ("Q4", "absolute difference (unsigned)", 2, lambda x, y: s64(abs(u(x) - u(y))), lambda x, y: z3.If(z3.UGE(x, y), x - y, y - x)),
        ("Q5", "1 if x and y have the same sign, else 0", 2, lambda x, y: int((x < 0) == (y < 0)), lambda x, y: b((x < 0) == (y < 0), x)),
        ("H1", "parity of x", 1, par, zpar),
        ("H2", "population count", 1, lambda x: bin(u(x)).count("1"), zpop),
        ("H3", "round up to a power of two (unsigned)", 1, rup, zrup),
    ]
    return [{"id": t[0], "what": t[1], "nin": t[2], "py": t[3], "z3": t[4]} for t in T]


def to_z3(prog, xs):
    ops = V.z3_ops()
    env = list(xs)
    for f, args in prog:
        env.append(ops[V.NAMES[f]](*[env[a] for a in args]))
    return env[-1]


def run_prog(prog, ins):
    env = list(ins)
    for f, args in prog:
        env.append(V.apply(f, [env[a] for a in args]))
    return env[-1]


def text(prog, nin):
    names = [f"x{i}" for i in range(nin)] + [f"t{k}" for k in range(len(prog))]
    return "; ".join(f"{names[nin + k]} = {V.NAMES[f]}({', '.join(names[a] for a in args)})" for k, (f, args) in enumerate(prog))


class Superopt:
    def __init__(self, partner=False, max_values=30_000_000, max_bytes=3_000_000_000):
        import xe
        self.E = xe.Engine(V)
        self.E.lib.xe_set_partner(int(partner))
        self.max_values, self.max_bytes = max_values, max_bytes
        self.partner = partner

    def search(self, nin, ins, outs, maxl, time_limit):
        task = {"sig": ["I"] * nin, "ins": [list(i) for i in ins], "outs": list(outs), "out_type": "I"}
        # memory: about 16 bytes a value per example plus 64 for the store; at most self.max_bytes in all
        self.E.lib.xe_set_max_values(int(min(self.max_values, self.max_bytes // (16 * len(ins) + 64))))
        r = self.E.search(task, maxl=maxl, time_limit=time_limit)
        if r.get("error"):
            raise RuntimeError(r["error"])
        if r["prog"] is None and r["ran_out"] and time_limit - r["cpu"] > 1e-3:
            self.E.set_dupl(2)                   # study 29: start again keeping copies of values found with other lines
            r2 = self.E.search(task, maxl=maxl, time_limit=time_limit - r["cpu"])
            self.E.set_dupl(0)
            r2["cpu"] += r["cpu"]
            r = r2
        return r

    def solve(self, t, time_limit=60.0, seed=0, n_start=5, max_ex=24, z3_ms=20000, n_cex=2, shrink=True):
        """CEGIS on one task; CPU of the search plus wall time of Z3 counts against time_limit. With partner lookup
        (fast, but its programs need not be shortest) and shrink, a proved program is then made shorter by CEGIS with
        the plain search limited to fewer lines, until that search runs through every candidate without a fit
        ("fewer exhausted": the search, with its restart that keeps copies, found no shorter program that fits the
        examples gathered) or the time is up ("not shown"). Without partner lookup the search goes by lines, so the
        first proved program is the shortest in its order ("line order"); the store keeps one derivation per value,
        so neither is a proof that no shorter program exists."""
        import z3
        rng = random.Random(seed * 100003 + zlib.crc32(t["id"].encode()))
        nin = t["nin"]
        ins = []
        while len(ins) < n_start:
            i = V.sample_inputs(rng, ["I"] * nin)
            if i not in ins:
                ins.append(i)
        ctx = z3.Context()                       # a context per task: Z3's answers do not depend on earlier tasks
        xs = [z3.BitVec(f"x{i}", 64, ctx) for i in range(nin)]
        st = {"ctx": ctx, "xs": xs, "spec": t["z3"](*xs), "spent": 0.0, "rounds": 0, "log": [], "ins": ins}
        r = self._cegis(t, st, 8 - nin, time_limit, max_ex, z3_ms, n_cex)
        if r["status"] != "proved":
            return r
        r["found by"] = "partner lookup" if self.partner else "plain"
        if not self.partner or not shrink:
            r["shortest"] = "line order" if not self.partner else "not checked"
            return r
        best = r
        self.E.lib.xe_set_partner(0)
        try:
            while best["lines"] > 1:
                r2 = self._cegis(t, st, best["lines"] - 1, time_limit, max_ex, z3_ms, n_cex)
                if r2["status"] == "proved":
                    r2["found by"] = "plain, shrinking"
                    best = r2
                    continue
                best["shortest"] = "fewer exhausted" if r2["status"] == "no program within the line limit" else f"not shown ({r2['status']})"
                break
            else:
                best["shortest"] = "fewer exhausted"
        finally:
            self.E.lib.xe_set_partner(int(self.partner))
        best.update({"rounds": st["rounds"], "spent": st["spent"], "examples": len(st["ins"]), "log": st["log"]})
        return best

    def _cegis(self, t, st, maxl, time_limit, max_ex, z3_ms, n_cex):
        import z3
        ctx, xs, ins, nin = st["ctx"], st["xs"], st["ins"], t["nin"]

        def done(status, **kw):
            return {"status": status, "rounds": st["rounds"], "examples": len(ins), "spent": st["spent"], "log": st["log"], **kw}
        while True:
            outs = [t["py"](*i) for i in ins]
            left = time_limit - st["spent"]
            if left <= 0:
                return done("time")
            r = self.search(nin, ins, outs, maxl, left)
            st["spent"] += r["cpu"]
            st["rounds"] += 1
            if r["prog"] is None:
                status = "time" if r["stopped"] else "no program within the line limit"
                if r.get("value_cap_hit"):
                    status = "value cap"
                return done(status)
            prog = r["prog"]
            assert all(run_prog(prog, i) == o for i, o in zip(ins, outs)), "C and Python disagree"
            s = z3.Solver(ctx=ctx)
            s.set("timeout", int(z3_ms))
            s.add(to_z3(prog, xs) != st["spec"])
            t0 = time.time()
            res = s.check()
            st["spent"] += time.time() - t0
            st["log"].append({"lines": len(prog), "max lines": maxl, "program": text(prog, nin), "search cpu": round(r["cpu"], 3), "z3": str(res)})
            if res == z3.unsat:
                return done("proved", program=text(prog, nin), lines=len(prog), values=r["values"])
            if res == z3.unknown:
                return done("z3 unknown")
            added = 0
            for _ in range(n_cex):                  # up to n_cex different counterexamples a round
                m = s.model()
                cex = [s64(m.eval(x, model_completion=True).as_long()) for x in xs]
                if cex in ins or len(ins) >= max_ex:
                    break
                ins.append(cex)
                added += 1
                s.add(z3.Or([x != z3.BitVecVal(v, 64, ctx) for x, v in zip(xs, cex)]))
                t0 = time.time()
                more = s.check()
                st["spent"] += time.time() - t0
                if more != z3.sat:
                    break
            if not added:
                return done("examples exhausted")


def main():
    cmd, args = sys.argv[1], dict(a.split("=", 1) for a in sys.argv[2:])
    f = os.path.join(RES, "superopt.json")
    if cmd == "show":
        for k, rows in json.load(open(f)).items():
            print(k)
            for r in rows:
                print(f"  {r['id']:4s} {r['status']:12s} {r.get('lines', ''):>2} {r.get('shortest', ''):12s} {r['spent']:7.2f}s rounds {r['rounds']:2d}  {r.get('program', '')}")
        return
    tl, partner, seed = float(args.get("time", 60)), int(args.get("partner", 0)), int(args.get("seed", 0))
    only = set(args["only"].split(",")) if "only" in args else None
    S = Superopt(partner=bool(partner))
    key = f"time={tl:g} partner={partner} seed={seed}"
    out = json.load(open(f)) if os.path.exists(f) else {}
    rows = []
    for t in _tasks():
        if only and t["id"] not in only:
            continue
        r = S.solve(t, time_limit=tl, seed=seed)
        r.update({"id": t["id"], "what": t["what"]})
        rows.append(r)
        print(f"{t['id']:4s} {r['status']:12s} {r.get('lines', ''):>2} {r.get('shortest', ''):12s} {r['spent']:7.2f}s rounds {r['rounds']:2d}  {r.get('program', '')}", flush=True)
    if not only:
        out[key] = rows
        json.dump(out, open(f, "w"), indent=1)


if __name__ == "__main__":
    main()
