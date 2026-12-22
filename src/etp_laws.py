"""The 4,694 equational laws and the implication table of the Equational Theories Project (github.com/teorth/
equational_theories, Apache-2.0), read as data. Only outcomes that the project proved in Lean are used; conjectured and
unknown ones are left out.

The files stay outside this repository; hashes pin them:
    data/equations.txt, data/2024-11-10-outcomes.json.zip, data/Austin_implications.txt   at COMMIT

`python3 -I src/etp_laws.py pack <etp data dir> <table.bin>` writes one byte per ordered pair (row = law assumed,
column = law concluded): 0 false, 1 true, 2 not proved either way, 3 false but true in every finite magma that the
project lists as such (an "Austin" pair, which no finite search can refute).
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import zipfile

COMMIT = "c680a76783d26778c910823416cc40a48df7518d"
SHA256 = {"equations.txt": "e30e1a6735011ff36fdb228d37b232eb7cda9d4a836cbbefc69c07e6871c8010",
          "2024-11-10-outcomes.json.zip": "eb8707f4de2d1487973a76200ced237ddb2650c1c483e12b826e0e1f49185cd0"}
N = 4694
FALSE, TRUE, UNPROVED, FALSE_INFINITE_ONLY = 0, 1, 2, 3
CODE = {"implicit_proof_false": 0, "explicit_proof_false": 0, "implicit_proof_true": 1, "explicit_proof_true": 1}


def sha256_file(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def parse_law(text: str) -> tuple:
    """'x = y ◇ (z ◇ x)' as ("forall", variables, ("eq", term, term)) with the operation named mul."""
    toks = re.findall(r"[a-z]|◇|\(|\)|=", text)
    pos = 0

    def factor():
        nonlocal pos
        t = toks[pos]
        pos += 1
        if t == "(":
            out = term()
            if toks[pos] != ")":
                raise ValueError(text)
            pos += 1
            return out
        if not t.isalpha():
            raise ValueError(text)
        return ("var", t)

    def term():
        nonlocal pos
        left = factor()
        while pos < len(toks) and toks[pos] == "◇":
            pos += 1
            left = ("app", "mul", (left, factor()))
        return left
    lhs = term()
    if toks[pos] != "=":
        raise ValueError(text)
    pos += 1
    rhs = term()
    if pos != len(toks):
        raise ValueError(text)
    return law(lhs, rhs)


def variables(t: tuple) -> list:
    if t[0] == "var":
        return [t[1]]
    return [v for a in t[2] for v in variables(a)]


def law(lhs: tuple, rhs: tuple) -> tuple:
    return ("forall", tuple(dict.fromkeys(variables(lhs) + variables(rhs))), ("eq", lhs, rhs))


def key(f: tuple) -> str:
    """A law up to variable names and the order of its sides."""
    def show(sides):
        names: dict = {}

        def t(x):
            if x[0] == "var":
                return names.setdefault(x[1], str(len(names)))
            return "(" + t(x[2][0]) + "*" + t(x[2][1]) + ")"
        return t(sides[0]) + "=" + t(sides[1])
    _, a, b = f[2]
    return min(show((a, b)), show((b, a)))


def dual(f: tuple) -> tuple:
    def t(x):
        return x if x[0] == "var" else ("app", "mul", (t(x[2][1]), t(x[2][0])))
    return law(t(f[2][1]), t(f[2][2]))


def load_laws(path: str) -> list[tuple]:
    if sha256_file(path) != SHA256["equations.txt"]:
        raise ValueError("equations.txt is not the pinned file")
    with open(path, encoding="utf-8") as f:
        out = [parse_law(line) for line in f if line.strip()]
    if len(out) != N or len({key(x) for x in out}) != N:
        raise ValueError("expected 4,694 distinct laws")
    return out


def split(laws: list[tuple]) -> list[str]:
    """'dev' or 'test' per law, by a hash of the law and its mirror image together, so that a law and its dual are
    always on one side. No outcome enters."""
    return ["dev" if hashlib.sha256(("UMSD-ETP-SPLIT:" + min(key(f), key(dual(f)))).encode()).digest()[0] < 64
            else "test" for f in laws]


def pack(data_dir: str, out: str) -> None:
    name = "2024-11-10-outcomes.json.zip"
    path = f"{data_dir}/{name}"
    if sha256_file(path) != SHA256[name]:
        raise ValueError(f"{name} is not the pinned file")
    with zipfile.ZipFile(path) as z:
        doc = json.loads(z.read("outcomes.json"))
    if doc["equations"] != [f"Equation{i}" for i in range(1, N + 1)]:
        raise ValueError("unexpected order of laws")
    table = bytearray()
    for row in doc["outcomes"]:
        table += bytes(CODE.get(x, UNPROVED) for x in row)
    with open(f"{data_dir}/Austin_implications.txt") as f:
        for a, b in re.findall(r"Equation(\d+)\D+Equation(\d+)", f.read()):
            k = (int(a) - 1) * N + int(b) - 1
            if table[k] == FALSE:
                table[k] = FALSE_INFINITE_ONLY
    if len(table) != N * N:
        raise ValueError("table size")
    with open(out, "wb") as f:
        f.write(table)
    print(json.dumps({"sha256": hashlib.sha256(table).hexdigest(), "counts": {str(k): table.count(k) for k in range(4)}}))


if __name__ == "__main__":
    if sys.argv[1:2] != ["pack"]:
        raise SystemExit(__doc__)
    pack(sys.argv[2], sys.argv[3])
