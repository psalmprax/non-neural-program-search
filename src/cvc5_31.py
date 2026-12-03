"""Study 31's symbolic-solver baseline: cvc5's SyGuS solver on each task, as programming by example over SMT-LIB
strings and integers (the grammar below, with the task's constants), through cvc5's Python API.

A task becomes: synth-fun f over the inputs, with a grammar of str.++, str.substr, str.at, str.len, str.indexof,
str.replace, str.replace_all, str.prefixof, str.suffixof, str.contains, str.to_int, str.from_int, str.to_upper,
str.to_lower, ite, +, -, and the constants (BUSTLE's extractor on the training examples, plus "", 0, 1, 2, 3, -1);
one constraint per training example. The solver's answer is checked by evaluating it on the training examples and
run on the held-out ones in Python.

    python3 cvc5_31.py <set> [t=10]   -> results/cvc5_31_<set>.json   (each task in its own process, CPU-limited)
"""
import json
import os
import resource
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "results")


def solve_one(task, t_max):
    """runs in a child process: returns the solution as an SMT-LIB term, or None"""
    import cvc5
    from cvc5 import Kind
    import bustle
    tm = cvc5.TermManager()
    s = cvc5.Solver(tm)
    s.setOption("sygus", "true")
    s.setOption("incremental", "false")
    s.setOption("tlimit", str(int(t_max * 1000)))
    s.setLogic("ALL")
    S, I, B = tm.getStringSort(), tm.getIntegerSort(), tm.getBooleanSort()
    nin = len(task["train_in"][0])
    xs = [tm.mkVar(S, f"x{k}") for k in range(nin)]
    start, si, sb = tm.mkVar(S, "Start"), tm.mkVar(I, "I"), tm.mkVar(B, "Bo")
    g = s.mkGrammar(xs, [start, si, sb])
    consts = bustle.constants(task["train_in"], task["train_out"])
    strs = {c for c in consts if isinstance(c, str)} | {"", " "}
    ints = {c for c in consts if isinstance(c, int) and not isinstance(c, bool)} | {0, 1, 2, 3, -1}
    k = lambda kind, *a: tm.mkTerm(kind, *a)
    g.addRules(start, list(xs) + [tm.mkString(c) for c in sorted(strs)] + [
        k(Kind.STRING_CONCAT, start, start), k(Kind.STRING_SUBSTR, start, si, si), k(Kind.STRING_CHARAT, start, si),
        k(Kind.STRING_REPLACE, start, start, start), k(Kind.STRING_REPLACE_ALL, start, start, start),
        k(Kind.STRING_FROM_INT, si), k(Kind.STRING_TO_UPPER, start), k(Kind.STRING_TO_LOWER, start), k(Kind.ITE, sb, start, start)])
    g.addRules(si, [tm.mkInteger(c) for c in sorted(ints)] + [
        k(Kind.STRING_LENGTH, start), k(Kind.STRING_INDEXOF, start, start, si), k(Kind.STRING_TO_INT, start), k(Kind.ADD, si, si), k(Kind.SUB, si, si)])
    g.addRules(sb, [k(Kind.STRING_PREFIX, start, start), k(Kind.STRING_SUFFIX, start, start), k(Kind.STRING_CONTAINS, start, start),
                    k(Kind.EQUAL, start, start), k(Kind.LEQ, si, si)])
    f = s.synthFun("f", xs, S, g)
    for ins, out in zip(task["train_in"], task["train_out"]):
        s.addSygusConstraint(k(Kind.EQUAL, k(Kind.APPLY_UF, f, *[tm.mkString(x) for x in ins]), tm.mkString(out)))
    r = s.checkSynth()
    if not r.hasSolution():
        return None
    return str(s.getSynthSolution(f))


def child(path, t_max):
    task = json.load(open(path))
    resource.setrlimit(resource.RLIMIT_CPU, (int(t_max) + 5, int(t_max) + 10))
    resource.setrlimit(resource.RLIMIT_AS, (3 << 30, 3 << 30))
    t0 = time.process_time()
    sol = solve_one(task, t_max)
    print(json.dumps({"solution": sol, "cpu": time.process_time() - t0}))


def main():
    if sys.argv[1] == "--child":
        child(sys.argv[2], float(sys.argv[3]))
        return
    raise SystemExit("set-level runs are written once cvc5 can be installed (see the README)")


if __name__ == "__main__":
    main()
