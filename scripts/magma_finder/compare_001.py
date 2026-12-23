"""MAGMA-COMPARE-001: the model finder against Mace4 and Vampire on development laws (docs/prereg_magma_compare_001.md).

    python3 scripts/magma_finder/compare_001.py --laws <json list> --out <dir> --etp <etp data dir> --mace4 <binary> --vampire <binary>

One law, one tool, one process group on one core, stopped after the same number of seconds; two at a time on two cores, in an order
that rotates the tools. Every reported model is parsed and checked by plain evaluation here. A finished run is not repeated.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from multiprocessing import Pool

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
import etp_laws as E  # noqa: E402
import magma_finder as M  # noqa: E402
import magma_sealed as S  # noqa: E402

TOOLS = ("ours", "mace4", "vampire")
MAX_SIZE = 40
# ours: the finder with two quick symmetric rounds first, so that a short limit is not spent on the small sizes alone
OURS = """
import json, sys
sys.path.insert(0, {src!r})
import etp_laws as E, magma_finder as M
f = [E.parse_law(sys.argv[1])]
r = M.find(f, None, max_size=40, sat_sizes=1, rounds=(100_000, 3_000_000))
if not r["found"]:
    r = M.find(f, None, max_size=40, sat_sizes=8, sat_steps=50_000_000, rounds=(100_000_000, 1_000_000_000))
print("MODEL " + json.dumps(r["found"]))
"""


def term(t, name, var):
    if t[0] == "var":
        return var[t[1]]
    return f"{name}({term(t[2][0], name, var)},{term(t[2][1], name, var)})"


def mace4_input(f):
    var = {v: "xyzuvw"[i] for i, v in enumerate(M.names(f))}
    return f"formulas(assumptions).\n{term(f[2][1], 'm', var)} = {term(f[2][2], 'm', var)}.\nc1 != c2.\nend_of_list.\n"


def tptp_input(f):
    var = {v: f"X{i}" for i, v in enumerate(M.names(f))}
    return (f"fof(law,axiom,![{','.join(var.values())}]:({term(f[2][1], 'm', var)}={term(f[2][2], 'm', var)})).\n"
            "fof(two,axiom,?[A,B]:A!=B).\n")


def mace4_model(out):
    m = re.search(r"interpretation\(\s*(\d+),.*?function\(m\(_,_\),\s*\[([\d,\s]+)\]\)", out, re.S)
    return m and (int(m.group(1)), [int(x) for x in m.group(2).split(",")])


def vampire_model(out):
    """The finite model as Vampire prints it: m(a,b) = c over named elements."""
    cells = re.findall(r"\bm\(([^(),]+),([^(),]+)\)\s*=\s*([\w$'!]+)", out)
    if "Finite Model Found" not in out or not cells:
        return None
    names = sorted({x.strip() for c in cells for x in c})
    n, at = len(names), {x: i for i, x in enumerate(names)}
    table = [None] * (n * n)
    for a, b, c in cells:
        table[at[a.strip()] * n + at[b.strip()]] = at[c.strip()]
    return None if None in table else (n, table)


def run(job):
    tool, number, text, seconds, bins = job
    f = E.parse_law(text)
    if tool == "ours":
        cmd, given = [sys.executable, "-c", OURS.format(src=os.path.join(ROOT, "src")), text], ""
    elif tool == "mace4":
        cmd, given = [bins["mace4"], "-n", "2", "-N", str(MAX_SIZE), "-t", str(seconds), "-b", "3000"], mace4_input(f)
    else:
        cmd, given = [bins["vampire"], "-sa", "fmb", "-t", str(seconds), "-m", "3000"], tptp_input(f)
    with tempfile.TemporaryFile("w+") as out:
        start = time.time()
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=out, stderr=subprocess.STDOUT, text=True, start_new_session=True)
        try:
            p.communicate(given, timeout=seconds + 1)
        except subprocess.TimeoutExpired:
            pass
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        p.wait()
        used = round(time.time() - start, 2)
        out.seek(0)
        said = out.read()
    if tool == "ours":
        m = re.search(r"^MODEL (\{.*\})$", said, re.M)
        x = m and json.loads(m.group(1))
        found = x and (x["n"], x["table"])
        extra = {"cycles": x.get("cycles")} if x else {}
    else:
        found, extra = (mace4_model if tool == "mace4" else vampire_model)(said), {}
    rec = {"law": number, "tool": tool, "seconds": used, "n": None, **extra}
    if found:
        n, table = found
        rec |= {"n": n, "table": table, "checked": n > 1 and len(table) == n * n and M.holds(f, table, n)}
    elif tool != "ours":
        rec["said"] = " | ".join(re.findall(r"^.*(?:exiting|Termination reason|Fatal|ERROR|error).*$", said, re.M | re.I)[:3])[:300]
    elif "Traceback" in said:
        rec["said"] = said[-300:]
    return rec


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    for x in ("--laws", "--out", "--etp", "--mace4", "--vampire"):
        ap.add_argument(x, required=True)
    ap.add_argument("--seconds", type=int, required=True)
    args = ap.parse_args()
    lines = S.load_laws5(os.path.join(args.etp, "eq_size5.txt"))
    sealed = S.sealed_keys(lines)
    laws = json.load(open(args.laws))
    for i in laws:
        f = E.parse_law(lines[i - 1])
        if E.key(f) in sealed or E.key(E.dual(f)) in sealed:
            raise SystemExit("a sealed law is in the list")
    os.makedirs(args.out, exist_ok=True)
    path = os.path.join(args.out, "rows.jsonl")
    done = {(r["law"], r["tool"]) for r in map(json.loads, open(path))} if os.path.exists(path) else set()
    bins = {"mace4": args.mace4, "vampire": args.vampire}
    jobs = [(TOOLS[(k + r) % 3], i, lines[i - 1], args.seconds, bins) for k, i in enumerate(laws) for r in range(3)]
    jobs = [j for j in jobs if (j[1], j[0]) not in done]
    with Pool(2) as pool:
        for r in pool.imap_unordered(run, jobs):
            with open(path, "a") as g:
                g.write(json.dumps(r) + "\n")
            print(r["law"], r["tool"], r["n"], r.get("checked"), r["seconds"], r.get("said", ""), flush=True)
    print("ALLDONE")


if __name__ == "__main__":
    main()
