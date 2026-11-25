"""Self-discovered rewrite rules.

The system experiments on its own DSL: it runs every program of length <= 3 on a fixed battery of
inputs and records which programs behave identically. A program is *reducible* if it behaves like a
shortlex-smaller program. Search then never extends a prefix that ends in a reducible pair/triple,
and training programs are rewritten to their canonical form.

Check used before a rule is adopted: identical outputs on (a) EVERY list of length 0-4 over the
values {-2,...,3} (1,555 lists, bounded-exhaustive) and (b) 400 random lists of length 5-9 over
-9..9. This is bounded verification, not a proof for all inputs.
"""
import itertools
import pickle
import os
import random

from dsl import FUNCS, NPRIM, VAL_CAP


def battery(n_random=400, seed=7):
    vals = [-2, -1, 0, 1, 2, 3]
    tests = [list(t) for n in range(5) for t in itertools.product(vals, repeat=n)]
    r = random.Random(seed)
    tests += [[r.randint(-9, 9) for _ in range(r.randint(5, 9))] for _ in range(n_random)]
    return tests


def _sig(states):
    return hash(tuple(tuple(s) if s is not None else None for s in states))


def _step(states, tok):
    f = FUNCS[tok]
    out = []
    for s in states:
        if s is None:
            out.append(None)
            continue
        y = f(s)
        out.append(None if (y and max(max(y), -min(y)) > VAL_CAP) else y)
    return out


def discover(max_len=3, cache="rules_cache.pkl"):
    """Returns dict with forbidden pairs / triples and the reduction map for pairs."""
    if cache and os.path.exists(cache):
        return pickle.load(open(cache, "rb"))
    tests = battery()
    quick = tests[::8]                                     # cheap first-pass signature
    full_state = {(): tests}
    canon_full = {_sig(tests): ()}                          # full signature -> smallest program
    reduce_map, forbid2, forbid3 = {}, set(), set()
    singles = {}
    for a in range(NPRIM):
        st = _step(tests, a)
        singles[(a,)] = st
        canon_full.setdefault(_sig(st), (a,))
    pairs = {}
    for a in range(NPRIM):
        for b in range(NPRIM):
            st = _step(singles[(a,)], b)
            s = _sig(st)
            if s in canon_full:
                forbid2.add((a, b))
                reduce_map[(a, b)] = canon_full[s]
            else:
                canon_full[s] = (a, b)
                pairs[(a, b)] = st
    if max_len >= 3:
        for (a, b), st in pairs.items():
            for c in range(NPRIM):
                if (b, c) in forbid2:
                    continue
                s = _sig(_step(st, c))
                if s in canon_full:
                    forbid3.add((a, b, c))
                    reduce_map[(a, b, c)] = canon_full[s]
                else:
                    canon_full[s] = (a, b, c)
    out = {"forbid2": forbid2, "forbid3": forbid3, "reduce": reduce_map, "n_tests": len(tests)}
    if cache:
        pickle.dump(out, open(cache, "wb"))
    return out


def canonicalize(prog, rules):
    """Rewrite a program until no reducible pair/triple remains."""
    prog = tuple(prog)
    red = rules["reduce"]
    changed = True
    while changed:
        changed = False
        for n in (2, 3):
            for i in range(len(prog) - n + 1):
                key = prog[i:i + n]
                if key in red:
                    prog = prog[:i] + red[key] + prog[i + n:]
                    changed = True
                    break
            if changed:
                break
    return list(prog)


if __name__ == "__main__":
    import time
    from dsl import NAMES, make_dataset, run
    t0 = time.time()
    R = discover(cache=None)
    print(f"discovery took {time.time()-t0:.1f}s on {R['n_tests']} test inputs")
    print(f"reducible pairs: {len(R['forbid2'])} of {NPRIM**2}; reducible triples (beyond pairs): {len(R['forbid3'])}")
    ex = sorted(R["forbid2"])[:0]
    shown = 0
    for k, v in R["reduce"].items():
        if len(k) == 2 and shown < 12:
            print("   ", [NAMES[t] for t in k], "->", [NAMES[t] for t in v] or "identity")
            shown += 1
    # soundness spot-check on real tasks: canonical form must still solve every task it came from
    bad = short = 0
    for regime in ("idiom", "uniform"):
        for t in make_dataset(5000, regime, 100):
            c = canonicalize(t["prog"], R)
            short += len(c) < len(t["prog"])
            if [run(c, a) for a in t["ins"]] != t["outs"]:
                bad += 1
    print(f"canonicalised 10000 dev training programs: {short} got shorter, {bad} no longer solve their task")
    pickle.dump(R, open("rules_cache.pkl", "wb"))
