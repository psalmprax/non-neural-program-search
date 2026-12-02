"""Study 30: BUSTLE's string language in Python, as the reference for sx.c.

The 22 operations, BUSTLE's small-value filter, the constant extractor and the input generator follow
google-research/crossbeam (Apache-2.0; commit c43cb52): crossbeam/dsl/bustle_operations.py,
crossbeam/dsl/domains.py, crossbeam/datasets/bustle_data.py. They are written again here from those files (none of
that code is run). An operation that raises on any example makes the value invalid, as there.
"""
import itertools
import json
import random
import re

# name, argument types, result type ('S' string, 'I' integer, 'B' boolean); the order of get_operations()
OPS = [("Add", "II", "I"), ("Concatenate", "SS", "S"), ("Find", "SS", "I"), ("Find", "SSI", "I"), ("Left", "SI", "S"), ("Len", "S", "I"),
       ("Mid", "SII", "S"), ("Minus", "II", "I"), ("Replace", "SIIS", "S"), ("Right", "SI", "S"), ("Trim", "S", "S"), ("Lower", "S", "S"),
       ("Upper", "S", "S"), ("Proper", "S", "S"), ("Rept", "SI", "S"), ("Substitute", "SSS", "S"), ("Substitute", "SSSI", "S"),
       ("To_Text", "I", "S"), ("If", "BSS", "S"), ("Exact", "SS", "B"), ("Gt", "II", "B"), ("Gte", "II", "B")]


class Bad(Exception):
    pass


def apply(f, a):
    """One operation on one example's arguments; raises Bad where the original raises."""
    if f == 0:
        return a[0] + a[1]
    if f == 1:
        return a[0] + a[1]
    if f == 2:
        find, within = a
        i = within.find(find)
        if i < 0:
            raise Bad
        return i + 1
    if f == 3:
        find, within, start = a
        if start <= 0 or start > len(within):
            raise Bad
        i = within.find(find, start - 1)
        if i < 0:
            raise Bad
        return i + 1
    if f == 4:
        txt, n = a
        if n < 0:
            raise Bad
        return txt[:n]
    if f == 5:
        return len(a[0])
    if f == 6:
        txt, start, n = a
        if start <= 0 or n < 0:
            raise Bad
        return txt[start - 1:start - 1 + n]
    if f == 7:
        return a[0] - a[1]
    if f == 8:
        text, start, n, rep = a
        if start <= 0 or n < 0:
            raise Bad
        return text[:start - 1] + rep + text[start - 1 + n:]
    if f == 9:
        txt, n = a
        if n < 0:
            raise Bad
        return txt[max(0, len(txt) - n):]
    if f == 10:
        return re.sub(" +", " ", a[0].strip(" "))
    if f == 11:
        return a[0].lower()
    if f == 12:
        return a[0].upper()
    if f == 13:
        return a[0].title()
    if f == 14:
        txt, times = a
        if times < 0 or len(txt) * times > MAX_STR:
            raise Bad
        return txt * times
    if f == 15:
        source, search, rep = a
        return source if search == "" else source.replace(search, rep)
    if f == 16:
        source, search, rep, occ = a
        if occ < 0:
            raise Bad
        if search == "":
            return source
        if occ == 0:
            return source.replace(search, rep)
        idx = -1
        for _ in range(occ):
            idx += 1
            idx = source.find(search, idx)
            if idx == -1:
                break
        return source[:idx] + rep + source[idx + len(search):] if idx != -1 else source
    if f == 17:
        return str(a[0])
    if f == 18:
        return a[1] if a[0] else a[2]
    if f == 19:
        return a[0] == a[1]
    if f == 20:
        return a[0] > a[1]
    if f == 21:
        return a[0] >= a[1]
    raise ValueError(f)


MAX_STR = 100          # BUSTLE's filter; sx.Engine.set_max_len changes it here and in C together


def small(x):
    """BUSTLE's small-value filter (domains.py)"""
    if isinstance(x, bool):
        return True
    if isinstance(x, int):
        return abs(x) < MAX_STR
    return len(x) < MAX_STR


def typ(x):
    return "B" if isinstance(x, bool) else ("I" if isinstance(x, int) else "S")


# ------------------------------------------------------------------------------------------- constants
ALWAYS = ["", 0, 1, 2, 3, 99]
COMMON = [" ", ",", ".", "!", "?", "(", ")", "[", "]", "<", ">", "{", "}", "-", "+", "_", "/", "$", "#", ":", ";", "@", "%", "0"]


def lcs(a, b):
    """the longest common substring, the first of the longest found scanning a then b, as compute_lcs"""
    best, bl = "", 0
    dp = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            if a[i - 1] == b[j - 1]:
                dp[i][j] = dp[i - 1][j - 1] + 1
                if dp[i][j] > bl:
                    bl = dp[i][j]
                    best = a[i - bl:i]
    return best


def constants(inputs, outputs):
    """BUSTLE's extractor (bustle_constants_extractor): always '', 0, 1, 2, 3, 99; the longest common substring of
    every pair of outputs, or of inputs of one column, when it has two characters or more; each common string
    constant that occurs in an input or output. Sorted by length and then text (the original meant to sort, but
    dropped the result; with observational equivalence only ties between equal values could depend on the order)."""
    cols = [list(c) for c in zip(*inputs)] if inputs else []
    if all(isinstance(o, str) for o in outputs):
        cols.append(list(outputs))
    found = set()
    for col in cols:
        for x, y in itertools.combinations(col, 2):
            s = lcs(x, y)
            if len(s) >= 2:
                found.add(s)
    for c in COMMON:
        if any(c in s for col in cols for s in col):
            found.add(c)
    return ALWAYS + sorted(found, key=lambda s: (len(s), s))


# ------------------------------------------------------------------------------------------- programs
def run(prog, inputs, consts):
    """prog: a tree (op, [children]) or ('in', k) or ('const', k); evaluated on one example. None on a Bad."""
    def ev(node):
        kind = node[0]
        if kind == "in":
            return inputs[node[1]]
        if kind == "const":
            return consts[node[1]]
        f, kids = node
        a = [ev(k) for k in kids]
        if any(x is None for x in a) or "".join(typ(x) for x in a) != OPS[f][1]:
            return None
        try:
            v = apply(f, a)
        except Bad:
            return None
        return v if small(v) else None
    return ev(prog)


def show(prog, consts, names):
    kind = prog[0]
    if kind == "in":
        return names[prog[1]]
    if kind == "const":
        c = consts[prog[1]]
        return repr(c)
    f, kids = prog
    return f"{OPS[f][0]}({', '.join(show(k, consts, names) for k in kids)})"


# ------------------------------------------------------------------------------------------- tasks
def load(path):
    """BUSTLE's JSON task files (crossbeam/data/new/new_benchmarks.json, crossbeam/data/sygus/sygus_benchmarks.json):
    trainExamples and testExamples, each {'inputs': [...], 'output': ...}."""
    out = []
    for t in json.load(open(path)):
        out.append({"name": t["name"], "train_in": [e["inputs"] for e in t["trainExamples"]], "train_out": [e["output"] for e in t["trainExamples"]],
                    "test_in": [e["inputs"] for e in t["testExamples"]], "test_out": [e["output"] for e in t["testExamples"]]})
    return out


# ------------------------------------------------------------------------------------------- the input generator
CHARSETS = ["ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz", "0123456789", " ", ".,-+_@$/"]


def gen_string(rng):
    """GenerateData::randomInput as in bustle_data.bustle_input_generator"""
    length = rng.randint(1, 10)
    usable = [c for c in CHARSETS if rng.random() < 0.25] or [CHARSETS[1]]
    return "".join(rng.choice(rng.choice(usable)) for _ in range(length))


def gen_inputs(rng, num_inputs, num_examples):
    """bustle_data.bustle_inputs_dict_generator: one or two formats of slots shared between inputs and examples"""
    formats, max_symbol = [], 0
    for _ in range(rng.randint(1, 2)):
        slots = [rng.randint(1, 3) for _ in range(num_inputs)]
        ns = sum(slots)
        max_symbol = max(max_symbol, ns - 1)
        formats.append([[rng.randrange(ns) for _ in range(k)] for k in slots])
    persistent = {s: gen_string(rng) for s in range(max_symbol) if rng.random() < 0.25}
    ex = []
    for _ in range(num_examples):
        form = rng.choice(formats)
        sym = dict(persistent)
        row = []
        for i in range(num_inputs):
            s = ""
            for k in form[i]:
                if k not in sym:
                    sym[k] = gen_string(rng)
                s += sym[k]
            row.append(s)
        ex.append(row)
    return ex
