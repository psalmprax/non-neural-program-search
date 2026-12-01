"""Study 28: what every vocabulary shares in Python - running programs, making tasks, fresh inputs.

A vocabulary is a module with:
  NAME, ELEM (a ctypes integer type), MAXLEN, N_EX
  FUNCS: [(name, argument types, result type, function)], types "L" (a sequence: list of ints or a string) and "I"
  apply(f, args): the value, or None for a crash (values outside the vocabulary's range included)
  SIGS: [(input types, weight)]; sample_inputs(rng, sig): one input of each type
  to_codes(v): a sequence value as a list of ints (C cells); from_codes(codes): back
  DOM_SETUP: two numbers for the C vocabulary's setup
  MIN_OUT: the least total length of list outputs over the examples
Programs are [(function, (argument variables))], inputs first, as in deepcoder.py.
"""
import itertools
import random

L_, I_ = "L", "I"


def arg_choices(V, types, f):
    pools = [[i for i, t in enumerate(types) if t == w] for w in V.FUNCS[f][1]]
    return list(itertools.product(*pools))


def run(V, prog, sig, ins):
    env = list(ins)
    for f, args in prog:
        v = V.apply(f, [env[a] for a in args])
        if v is None:
            return None
        env.append(v)
    return env


def check(V, task, prog):
    for ins, out in zip(task["ins"], task["outs"]):
        env = run(V, prog, task["sig"], ins)
        if env is None or env[-1] != out or V.FUNCS[prog[-1][0]][2] != task["out_type"]:
            return False
    return True


def make_task(V, rng, L, n_ex=None, tries=10 ** 6):
    """A random program of L lines whose every computed line is read, run on n_ex sampled inputs. Rejected: a crash
    on any example, the same output on every example, an output equal to an input, list outputs that are almost
    empty. Whether a shorter program fits is not checked here (certify does it)."""
    n_ex = n_ex or V.N_EX
    for _ in range(tries):
        sig = rng.choices([s for s, _ in V.SIGS], [w for _, w in V.SIGS])[0]
        types, prog = list(sig), []
        for _ in range(L):
            f = rng.randrange(len(V.FUNCS))
            ch = arg_choices(V, types, f)
            if not ch:
                break
            prog.append((f, rng.choice(ch)))
            types.append(V.FUNCS[f][2])
        if len(prog) < L:
            continue
        used = {a for _, args in prog for a in args}
        if any(i not in used for i in range(len(sig), len(types) - 1)):
            continue
        exs = []
        for _ in range(n_ex):
            ins = V.sample_inputs(rng, sig)
            env = run(V, prog, sig, ins)
            if env is None:
                break
            exs.append((ins, env[-1]))
        if len(exs) < n_ex:
            continue
        outs = [o for _, o in exs]
        if len({repr(o) for o in outs}) < 2 or any(any(o == x for x in ins) for ins, o in exs):
            continue
        if types[-1] == L_ and sum(len(o) for o in outs) < V.MIN_OUT:
            continue
        return {"sig": list(sig), "prog": prog, "ins": [e[0] for e in exs], "outs": outs, "out_type": types[-1]}
    raise RuntimeError("no task")


def fresh_inputs(V, task, seed, n=20, max_tries=20000):
    """Up to n new inputs (from the vocabulary's sampler) on which the reference program runs, with its outputs."""
    rng, out, seen = random.Random(seed), [], {repr(x) for x in task["ins"]}
    for _ in range(max_tries):
        ins = V.sample_inputs(rng, task["sig"])
        key = repr(ins)
        if key in seen:
            continue
        seen.add(key)
        env = run(V, task["prog"], task["sig"], ins)
        if env is None:
            continue
        out.append((ins, env[-1]))
        if len(out) == n:
            break
    return out


def right_on(V, task, prog, fresh):
    for ins, ref in fresh:
        env = run(V, prog, task["sig"], ins)
        if env is None or env[-1] != ref:
            return False
    return True


def order(V, k):
    """The k-th fixed order of the vocabulary's functions (k = 0: its own order)."""
    p = list(range(len(V.FUNCS)))
    if k:
        random.Random(28000 + k).shuffle(p)
    return p
