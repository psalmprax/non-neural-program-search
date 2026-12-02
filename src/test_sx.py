"""Checks of sx.c (study 30) against bustle.py. python3 test_sx.py
1. Every operation gives the same value or error in C and in Python on random arguments, characters beyond ASCII
   included.
2. The plain search finds, for random programs on generated inputs, a program that Python's interpreter confirms
   on every example, of weight no greater than the program's (the search goes by weight and misses nothing).
3. A run repeats exactly."""
import random

import bustle
import sx

E = sx.Engine()
ODD = "äÉßİﬁΣσςǅ–’"


def c_case_ok(f, s):
    """sx.c's rule: a case change is available where each character used maps to exactly one character (and capital
    sigma is not lowered, which Python does by context)"""
    prev = False
    for c in s:
        lower = f == 11 or (f == 13 and prev)
        m = c.lower() if lower else (c.upper() if f == 12 else c.title())
        if len(m) != 1 or (lower and c == "Σ"):
            return False
        prev = c.isupper() or c.islower() or c.istitle()
    return True


def rand_arg(rng, t):
    if t == "S":
        s = bustle.gen_string(rng)
        if rng.random() < 0.2:
            s = "".join(rng.choice(ODD + s) for _ in range(rng.randint(0, 6)))
        if rng.random() < 0.1:
            s = "  " + s + "  " + s
        return s
    if t == "I":
        return rng.randint(-3, 12)
    return rng.random() < 0.5


def test_operations():
    rng = random.Random(1)
    n = 0
    for f, (name, args, ret) in enumerate(bustle.OPS):
        for _ in range(3000):
            a = [rand_arg(rng, t) for t in args]
            try:
                want = bustle.apply(f, a)
                want = want if bustle.small(want) else None
            except bustle.Bad:
                want = None
            got = E.apply(f, a)
            if f in (11, 12, 13) and not c_case_ok(f, a[0]):
                assert got is None, (name, a, got)     # sx.c: no case change where a character maps to more than one
                continue
            assert got == want and (want is None or type(got) == type(want)), (name, a, got, want)
            n += 1
    print("ok operations:", n, "calls")


def rand_prog(rng, nin, depth):
    """a random typed tree giving a string"""
    def build(t, d):
        if d == 0 or rng.random() < 0.3:
            if t == "S":
                return ("in", rng.randrange(nin)) if rng.random() < 0.7 else ("const", None, rng.choice([" ", ",", "-", "."]))
            if t == "I":
                return ("const", None, rng.choice([0, 1, 2, 3]))
            return None
        fs = [f for f, o in enumerate(bustle.OPS) if o[2] == t]
        f = rng.choice(fs)
        kids = [build(a, d - 1) for a in bustle.OPS[f][1]]
        return None if any(k is None for k in kids) else (f, kids)
    p = None
    while p is None or p[0] in ("in", "const"):
        p = build("S", depth)
    return p


def test_search():
    rng = random.Random(2)
    done = 0
    while done < 60:
        nin = rng.randint(1, 2)
        ins = bustle.gen_inputs(rng, nin, 4)
        p = rand_prog(rng, nin, rng.randint(1, 3))
        consts_used = []

        def fix(node):                                # constants of the program get indices in the task's list
            if node[0] == "const":
                if node[2] not in consts_used:
                    consts_used.append(node[2])
                return node
            if node[0] == "in":
                return node
            return (node[0], [fix(k) for k in node[1]])
        p = fix(p)
        consts = bustle.constants(ins, [""] * 4)
        for c in consts_used:
            if c not in consts:
                consts.append(c)

        def resolve(node):
            if node[0] == "const":
                return ("const", consts.index(node[2]))
            if node[0] == "in":
                return node
            return (node[0], [resolve(k) for k in node[1]])
        p = resolve(p)
        outs = [bustle.run(p, row, consts) for row in ins]
        if any(o is None for o in outs) or len(set(outs)) < 2 or any(o == x for row, o in zip(ins, outs) for x in row):
            continue

        def weight(node):
            return 1 if node[0] in ("in", "const") else 1 + sum(weight(k) for k in node[1])
        r = E.search(ins, outs, consts, max_exec=3_000_000, maxb=weight(p) + 1)
        if r["stopped"]:
            continue
        assert r["found"], (p, ins, outs)
        q = r["prog"]
        assert [bustle.run(q, row, consts) for row in ins] == outs and weight(q) <= weight(p), (bustle.show(q, consts, ["x0", "x1"]), bustle.show(p, consts, ["x0", "x1"]))
        r2 = E.search(ins, outs, consts, max_exec=3_000_000, maxb=weight(p) + 1)
        assert (r2["exec"], r2["prog"], r2["values"]) == (r["exec"], r["prog"], r["values"])
        done += 1
    print("ok search:", done, "programs")


if __name__ == "__main__":
    test_operations()
    test_search()
