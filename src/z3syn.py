"""Third study, part E: synthesis by constraint solving (no learning, no search heuristics of our own).

Every primitive of the list language is written as an SMT relation between two bounded symbolic
lists (length variable + 9 integer cells, cells beyond the length forced to 0). A program of length L
is L integer "which primitive" variables; for every example the chain input -> s1 -> ... -> output must
satisfy the selected relations. Solved with Z3 by iterative deepening on L and counter-example guided
refinement (start from 2 examples, add one whenever the returned program fails a held-back example).
"""
import time

import z3

from dsl import FUNCS, NPRIM, MAXLEN, TOK, NAMES, run

N = 9
BOUND = 10 ** 7


class SymList:
    def __init__(self, name=None, value=None):
        if value is not None:
            self.n = z3.IntVal(len(value))
            self.a = [z3.IntVal(value[i] if i < len(value) else 0) for i in range(N)]
            self.cons = []
        else:
            self.n = z3.Int(name + "_n")
            self.a = [z3.Int(f"{name}_{i}") for i in range(N)]
            self.cons = [self.n >= 0, self.n <= N] + [z3.And(v >= -BOUND, v <= BOUND) for v in self.a]


def _map(f):
    return lambda A, B, tag: z3.And(B.n == A.n, *[B.a[i] == z3.If(A.n > i, f(A.a[i]), 0) for i in range(N)])


def _filter(pred):
    def R(A, B, tag):
        keep = [z3.And(A.n > i, pred(A, i)) for i in range(N)]
        ones = [z3.If(k, 1, 0) for k in keep]
        cs = [B.n == z3.Sum(ones)]
        for i in range(N):
            ci = z3.Sum(ones[:i]) if i else z3.IntVal(0)
            for k in range(i + 1):
                cs.append(z3.Implies(z3.And(keep[i], ci == k), B.a[k] == A.a[i]))
        cs += [z3.Implies(B.n <= k, B.a[k] == 0) for k in range(N)]
        return z3.And(*cs)
    return R


def _rev(A, B, tag):
    return z3.And(B.n == A.n, *[z3.Implies(A.n == k, z3.And(*[B.a[i] == (A.a[k - 1 - i] if i < k else 0) for i in range(N)]))
                                for k in range(N + 1)])


def _rotl(A, B, tag):
    cs = [B.n == A.n]
    for k in range(N + 1):
        eqs = [B.a[i] == (A.a[i + 1] if i < k - 1 else (A.a[0] if i == k - 1 else 0)) for i in range(N)]
        cs.append(z3.Implies(A.n == k, z3.And(*eqs)))
    return z3.And(*cs)


def _take(m):
    return lambda A, B, tag: z3.And(B.n == z3.If(A.n < m, A.n, m), *[B.a[i] == z3.If(B.n > i, A.a[i], 0) for i in range(N)])


def _drop(m):
    return lambda A, B, tag: z3.And(B.n == z3.If(A.n > m, A.n - m, 0),
                                    *[B.a[i] == (z3.If(B.n > i, A.a[i + m], 0) if i + m < N else 0) for i in range(N)])


def _init(A, B, tag):
    return z3.And(B.n == z3.If(A.n > 0, A.n - 1, 0), *[B.a[i] == z3.If(B.n > i, A.a[i], 0) for i in range(N)])


def _cumsum(A, B, tag):
    return z3.And(B.n == A.n, B.a[0] == z3.If(A.n > 0, A.a[0], 0),
                  *[B.a[i] == z3.If(A.n > i, B.a[i - 1] + A.a[i], 0) for i in range(1, N)])


def _cummax(A, B, tag):
    return z3.And(B.n == A.n, B.a[0] == z3.If(A.n > 0, A.a[0], 0),
                  *[B.a[i] == z3.If(A.n > i, z3.If(A.a[i] > B.a[i - 1], A.a[i], B.a[i - 1]), 0) for i in range(1, N)])


def _diff(A, B, tag):
    return z3.And(B.n == z3.If(A.n > 0, A.n - 1, 0),
                  *[B.a[i] == (z3.If(B.n > i, A.a[i + 1] - A.a[i], 0) if i + 1 < N else 0) for i in range(N)])


def _sort(A, B, tag):
    p = [z3.Int(f"perm_{tag}_{i}") for i in range(N)]

    def select(idx):
        e = A.a[N - 1]
        for j in range(N - 2, -1, -1):
            e = z3.If(idx == j, A.a[j], e)
        return e
    cs = [B.n == A.n, z3.Distinct(*p)]
    for i in range(N):
        cs.append(z3.If(A.n > i, z3.And(p[i] >= 0, p[i] < A.n, B.a[i] == select(p[i])), z3.And(p[i] == i, B.a[i] == 0)))
        if i + 1 < N:
            cs.append(z3.Implies(A.n > i + 1, B.a[i] <= B.a[i + 1]))
    return z3.And(*cs)


REL = {
    "rev": _rev, "sort": _sort, "add1": _map(lambda v: v + 1), "sub1": _map(lambda v: v - 1), "mul2": _map(lambda v: 2 * v),
    "mul3": _map(lambda v: 3 * v), "div2": _map(lambda v: v / 2), "neg": _map(lambda v: -v), "sq": _map(lambda v: v * v),
    "abs": _map(lambda v: z3.If(v >= 0, v, -v)),
    "evens": _filter(lambda A, i: A.a[i] % 2 == 0), "odds": _filter(lambda A, i: A.a[i] % 2 == 1),
    "pos": _filter(lambda A, i: A.a[i] > 0), "negs": _filter(lambda A, i: A.a[i] < 0),
    "take2": _take(2), "take3": _take(3), "drop1": _drop(1), "drop2": _drop(2), "cumsum": _cumsum, "cummax": _cummax,
    "dedup": _filter(lambda A, i: z3.And(*[A.a[t] != A.a[i] for t in range(i)]) if i else z3.BoolVal(True)),
    "diff": _diff, "init": _init, "rotl": _rotl,
}
RELS = [REL[n] for n in NAMES]


def synthesize(task, time_limit=20.0):
    """Returns (program or None, seconds, solver calls)."""
    t0 = time.time()
    ins, outs = task["ins"], task["outs"]
    calls = 0
    for L in range(1, MAXLEN + 1):
        used = [0, 1]                                    # indices of examples currently in the formula
        while True:
            left = time_limit - (time.time() - t0)
            if left <= 0:
                return None, time.time() - t0, calls
            s = z3.Solver()
            s.set("timeout", int(left * 1000))
            ops = [z3.Int(f"op_{j}") for j in range(L)]
            for o in ops:
                s.add(o >= 0, o < NPRIM)
            for e in used:
                chain = [SymList(value=ins[e])] + [SymList(f"s_{e}_{j}") for j in range(1, L)] + [SymList(value=outs[e])]
                for sl in chain:
                    s.add(*sl.cons)
                for j in range(L):
                    s.add(z3.Or(*[z3.And(ops[j] == k, RELS[k](chain[j], chain[j + 1], f"{e}_{j}_{k}")) for k in range(NPRIM)]))
            calls += 1
            r = s.check()
            if r == z3.unsat:
                break                                    # no program of this length; go deeper
            if r != z3.sat:
                return None, time.time() - t0, calls     # timeout / unknown
            m = s.model()
            prog = [m[o].as_long() for o in ops]
            bad = [e for e in range(len(ins)) if run(prog, ins[e]) != outs[e]]
            if not bad:
                return prog, time.time() - t0, calls
            used.append(bad[0])
    return None, time.time() - t0, calls


def self_test(n_lists=12, seed=0):
    """Each relation must accept the true output of its primitive and reject a perturbed one."""
    import random
    rng = random.Random(seed)
    for k, name in enumerate(NAMES):
        for trial in range(n_lists):
            x = [rng.randint(-9, 9) for _ in range(rng.randint(0, 9))]
            y = FUNCS[k](x)
            s = z3.Solver()
            s.add(RELS[k](SymList(value=x), SymList(value=y), "t"))
            assert s.check() == z3.sat, (name, x, y)
            wrong = (y[:-1] + [y[-1] + 1]) if y else [1]
            s = z3.Solver()
            s.add(RELS[k](SymList(value=x), SymList(value=wrong), "t"))
            assert s.check() == z3.unsat, (name, x, wrong)
            B = SymList("b")                             # and the relation must DETERMINE the output
            s = z3.Solver()
            s.add(*B.cons)
            s.add(RELS[k](SymList(value=x), B, "t"))
            assert s.check() == z3.sat
            mdl = s.model()
            got = [mdl.eval(B.a[i], model_completion=True).as_long() for i in range(mdl.eval(B.n, model_completion=True).as_long())]
            assert got == y, (name, x, y, got)
    return True


if __name__ == "__main__":
    t0 = time.time()
    self_test()
    print(f"all 24 relations agree with the interpreter on random lists ({time.time()-t0:.1f}s)")
    from dsl import make_dataset
    for t in make_dataset(12, "uniform", 100):
        prog, secs, calls = synthesize(t, 20.0)
        print(len(t["prog"]), [NAMES[k] for k in t["prog"]], "->", None if prog is None else [NAMES[k] for k in prog], f"{secs:.1f}s calls={calls}", flush=True)
