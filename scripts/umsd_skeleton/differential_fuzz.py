"""T-BS4 differential fuzzing (docs/umsd_skeleton_canonical_form_v1.1.md, sections 10 and 11).

One generator, part of neither implementation, sends the same inputs to the Python reference (src/skeleton_canon.py)
and to the independent Rust build's batch mode (psalmprax/axiom-gtc, rust/skeleton_canon), and compares the output
lines byte for byte: canonical bytes, digest, orbit size, sigma and lambda. Error reasons are free text in both, so
two ERROR lines agree whatever their reasons, except that a Rust line reporting an internal error (a caught panic)
always counts as a divergence. The class seeds below are frozen before the registered run.

Classes A to E are section 10's. Set G (53 hand-written grammar edges, both validity and forms) is an addition that
section 10 does not ask for; it is reported separately and is not part of the 1,002,000 cases.

    PYTHONPATH=src python3 scripts/umsd_skeleton/differential_fuzz.py run --rust <skeleton-canon binary> \\
        --report <report.json> --divergences <divergences.jsonl> [--scale 1.0] [--rust-commit <sha>]
    PYTHONPATH=src python3 scripts/umsd_skeleton/differential_fuzz.py minimize --rust <binary> --line <hex>

--scale multiplies every class count (CI runs a small fraction; the registered check runs 1.0). Exit status: 0 when
nothing diverged, 1 otherwise.
"""
import argparse
import hashlib
import json
import os
import random
import re
import shlex
import subprocess
import sys
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "src"))
import skeleton_canon as K  # noqa: E402

CLASSES = {  # class: (seed, count), frozen before the registered run
    "A": (36001, 400_000),
    "B": (36002, 200_000),
    "C": (36003, 200_000),
    "D": (36004, 200_000),
    "E": (36005, 2_000),
}
KINDS = ["VF", "PI", "IF", "PH", "OT"]
CHUNK = 20_000
COEF = re.compile(r"-?\d+/\d+")


# ------------------------------------------------------------------------------------------------ coefficients

def coef(rng, small=12, tail=0.03, zero=0.0, unreduced=0.2):
    """A coefficient at the fixtures' sizes: mostly |p|, q <= 12; a tail (3%) as large as the fixtures' largest
    (|p| up to 10^6, q up to 2 * 10^11); optionally a zero coefficient (any q), and sometimes not in lowest terms."""
    r = rng.random()
    if r < zero:
        return f"0/{rng.randint(1, 9)}"
    if r < zero + tail:
        p, q = rng.randint(1, 10 ** 6), rng.randint(1, 2 * 10 ** 11)
    else:
        p, q = rng.randint(1, small), rng.randint(1, small)
    if rng.random() < 0.5:
        p = -p
    if rng.random() < unreduced:
        f = rng.randint(2, 4)
        p, q = p * f, q * f
    return f"{p}/{q}"


def mono(rng, n, top):
    m = [0] * n
    for _ in range(rng.randint(0, top)):
        m[rng.randrange(n)] += 1
    return m


def term(rng, c, m):
    factors = [f"x{i}^{e}" for i, e in enumerate(m) if e]
    rng.shuffle(factors)                                       # factor order is free in the input grammar
    return c + ("*" + "*".join(factors) if factors else "")


def poly(rng, n, k, top, **kw):
    terms = [term(rng, coef(rng, **kw), mono(rng, n, top)) for _ in range(k)]
    rng.shuffle(terms)
    return "|".join(terms)


def ph_row(rng, n, small=3):
    a = [coef(rng, small=small, tail=0.0) if rng.random() < 0.6 else "0/1" for _ in range(n)]
    if all(v == "0/1" for v in a):
        a[rng.randrange(n)] = coef(rng, small=small, tail=0.0)
    b = coef(rng, small=5, tail=0.0) if rng.random() < 0.7 else "0/1"
    return ",".join(a) + "<=" + b


# ------------------------------------------------------------------------------------------------ classes

def gen_a(rng, n_lo=1, n_hi=6, kind=None):
    """Class A: random systems of every kind at the fixtures' degree, arity and coefficient sizes."""
    kind = kind or rng.choice(KINDS)
    n = rng.randint(n_lo, n_hi)
    if kind == "IF" and n_hi <= 6:
        n = min(n, 5)
    if kind == "VF":
        parts = [f"E{i}:" + poly(rng, n, rng.randint(0, 4), 3, zero=0.03) for i in range(n)]
        rng.shuffle(parts)
        body = ";".join(parts)
    elif kind == "PI":
        body = poly(rng, n, rng.randint(1, 6), 3, zero=0.03)
    elif kind == "IF":
        body = ";".join(poly(rng, n, rng.randint(1, 4), 2, zero=0.03) for _ in range(rng.randint(1, 3)))
    elif kind == "PH":
        body = ";".join(ph_row(rng, n) for _ in range(rng.randint(1, 6)))
    else:
        body = ",".join(str(rng.randrange(n)) for _ in range(n * n))
    return kind, n, body


def gen_b(rng):
    """Class B: maximum symmetry: equal coefficients, all-equal terms, symmetric tables and polytopes."""
    kind = rng.choice(KINDS)
    n = rng.randint(1, 5 if kind == "IF" else 6)
    c = coef(rng, small=4, tail=0.0, unreduced=0.0)
    c0 = coef(rng, small=4, tail=0.0, unreduced=0.0)
    d = rng.randint(1, 3)
    pat = rng.randrange(4)
    if kind == "VF":
        if pat == 0:
            rhs = [f"{c}*x{i}^{d}" + (f"|{c0}" if rng.random() < 0.5 else "") for i in range(n)]
        elif pat == 1:
            rhs = ["|".join(f"{c}*x{j}^1" for j in range(n))] * n
        elif pat == 2:
            rhs = [f"{c}*x{i}^1" + ("|" + c0 + "*" + "*".join(f"x{j}^1" for j in range(n) if j != i) if n > 1 else "")
                   for i in range(n)]
        else:
            rhs = [c0] * n
        body = ";".join(f"E{i}:{r}" for i, r in enumerate(rhs))
    elif kind in ("PI", "IF"):
        power_sum = lambda e: "|".join(f"{c}*x{j}^{e}" for j in range(n))
        product = c + "*" + "*".join(f"x{j}^1" for j in range(n))
        pairs = "|".join(f"{c}*x{i}^1*x{j}^1" for i in range(n) for j in range(i + 1, n)) or product
        polys = [power_sum(d), product, pairs, power_sum(1) + "|" + c0]
        body = polys[pat] if kind == "PI" else ";".join(rng.sample(polys, rng.randint(1, 3)))
    elif kind == "PH":
        b = coef(rng, small=4, tail=0.0, unreduced=0.0).lstrip("-")
        unit = lambda i, s: ",".join(s if j == i else "0/1" for j in range(n))
        rows = [unit(i, "-1/1") + "<=0/1" for i in range(n)]
        if pat in (0, 1):                                      # simplex
            rows.append(",".join("1/1" for _ in range(n)) + "<=" + b)
        elif pat == 2:                                         # cube
            rows += [unit(i, "1/1") + "<=" + b for i in range(n)]
        rng.shuffle(rows)                                      # pat 3: the orthant alone
        body = ";".join(rows)
    else:
        if pat == 0:
            v = rng.randrange(n)
            table = [v] * (n * n)                              # constant
        elif pat == 1:
            table = [a for a in range(n) for _ in range(n)]    # left zero, a.b = a
        elif pat == 2:
            table = [b for _ in range(n) for b in range(n)]    # right zero, a.b = b
        else:
            table = [(a + b) % n for a in range(n) for b in range(n)]   # cyclic group
        body = ",".join(map(str, table))
    return kind, n, body


def gen_c(rng):
    """Class C: degenerate: n = 1, a single nonzero term, all-zero systems, negative leading coefficients, empty
    constraint sets."""
    sub = rng.randrange(5)
    if sub == 0:                                               # n = 1
        return gen_a(rng, 1, 1)
    if sub == 4:                                               # empty constraint sets
        return "PH", rng.randint(1, 6), ""
    kind = rng.choice(KINDS) if sub != 3 else rng.choice(["VF", "PI", "IF", "PH"])
    n = rng.randint(1, 5 if kind == "IF" else 6)
    if sub == 1:                                               # a single nonzero term, row or table entry
        if kind == "VF":
            i, one = rng.randrange(n), term(rng, coef(rng), mono(rng, n, 3))
            body = ";".join(f"E{j}:" + (one if j == i else "") for j in range(n))
        elif kind in ("PI", "IF"):
            body = term(rng, coef(rng), mono(rng, n, 3))
        elif kind == "PH":
            i = rng.randrange(n)
            body = ",".join(coef(rng, small=3, tail=0.0) if j == i else "0/1" for j in range(n))
            body += "<=" + coef(rng, small=5, tail=0.0)
        else:
            table = [0] * (n * n)
            table[rng.randrange(n * n)] = rng.randrange(n)
            body = ",".join(map(str, table))
    elif sub == 2:                                             # all-zero systems
        if kind == "VF":
            body = ";".join(f"E{j}:" + (f"0/{rng.randint(1, 5)}" if rng.random() < 0.3 else "") for j in range(n))
        elif kind == "PI":
            body = rng.choice(["", "0/1", "1/1*x0^1|-1/1*x0^1"])
        elif kind == "IF":
            body = rng.choice(["", ";", "0/3*x0^1", "1/2*x0^1|-1/2*x0^1"])
        elif kind == "PH":
            body = ""
        else:
            body = ",".join("0" for _ in range(n * n))
    else:                                                      # negative leading coefficients
        neg = lambda: "-" + coef(rng, tail=0.0).lstrip("-")
        if kind == "VF":
            body = ";".join(f"E{j}:" + "|".join([neg()] + [term(rng, coef(rng), mono(rng, n, 2))
                                                           for _ in range(rng.randint(0, 2))]) for j in range(n))
        elif kind in ("PI", "IF"):
            body = "|".join([neg()] + [term(rng, coef(rng), mono(rng, n, 2)) for _ in range(rng.randint(0, 3))])
        else:
            body = ";".join("-" + coef(rng, small=3, tail=0.0).lstrip("-") + "".join(
                "," + coef(rng, small=3, tail=0.0) for _ in range(n - 1)) + "<=" + coef(rng, small=5, tail=0.0)
                for _ in range(rng.randint(1, 4)))
    return kind, n, body


def mutate(rng, kind, n, body):
    """Class D: one mutation of a class-A input: a coefficient changed, two terms or rows swapped, one table entry
    changed."""
    if kind == "OT":
        vals = body.split(",")
        vals[rng.randrange(len(vals))] = str(rng.randrange(n))
        return kind, n, ",".join(vals)
    coefs = list(COEF.finditer(body))
    if rng.random() < 0.5 and coefs:
        m = rng.choice(coefs)
        new = coef(rng, small=3, tail=0.0) if kind == "PH" else coef(rng)
        return kind, n, body[:m.start()] + new + body[m.end():]     # coef() is never zero: no row becomes all-zero
    sep = ";" if kind in ("VF", "IF", "PH") else None
    parts = body.split(sep) if sep else [body]
    if kind == "PH":
        if len(parts) >= 2:
            i, j = rng.sample(range(len(parts)), 2)
            parts[i], parts[j] = parts[j], parts[i]
        return kind, n, ";".join(parts)
    p = rng.randrange(len(parts))
    label, rhs = parts[p].split(":", 1) if kind == "VF" else ("", parts[p])
    terms = rhs.split("|") if rhs else []
    if len(terms) >= 2:
        i, j = rng.sample(range(len(terms)), 2)
        terms[i], terms[j] = terms[j], terms[i]
        parts[p] = (label + ":" if kind == "VF" else "") + "|".join(terms)
    elif len(parts) >= 2:                                      # no two terms here: swap two equations or generators
        i, j = rng.sample(range(len(parts)), 2)
        parts[i], parts[j] = parts[j], parts[i]
    return kind, n, (sep or "").join(parts)


def gen_class(cls, rng):
    if cls == "A":
        return gen_a(rng)
    if cls == "B":
        return gen_b(rng)
    if cls == "C":
        return gen_c(rng)
    if cls == "D":
        return mutate(rng, *gen_a(rng))
    return gen_a(rng, 7, 8)


def inputs(scale):
    for cls, (seed, count) in CLASSES.items():
        rng = random.Random(seed)
        for i in range(max(1, round(count * scale))):
            kind, n, body = gen_class(cls, rng)
            yield cls, i, K.encode(kind, n, body).hex()


def h(kind, n, body):
    return K.encode(kind, n, body).hex()


GRAMMAR = [  # set G: hand-written grammar edges (both sides must agree on validity, and on the form when valid)
    h("PI", 1, "01/1*x0^1"), h("PI", 1, "1/01*x0^1"), h("PI", 1, "00/1|1/1*x0^1"), h("PI", 1, "+1/1*x0^1"),
    h("PI", 1, "-0/1|1/1*x0^1"), h("PI", 1, "1*x0^1"), h("VF", 1, "E01:1/1*x0^1"), h("PI", 1, "1/1*x0^01"),
    h("PI", 1, "1/1*x00^1"), h("OT", 2, "0,0,1,01"), h("PI", 2, "0/1*x5^1|1/1*x0^1"), h("PI", 2, "0/3*x1^1|1/1*x0^1"),
    h("IF", 2, ""), h("IF", 2, ";"), h("IF", 2, "1/1*x0^1;"), h("PH", 2, ""), h("PH", 2, ";"),
    h("PH", 2, "1/1,0/1<=1/1;"), h("PH", 2, "0/1,0/1<=1/1"), h("PH", 1, "1/1<=1/1;2/1<=2/1"), h("VF", 2, "E0:;E1:"),
    h("PI", 2, ""), h("PI", 1, "1/1*x0^1|-1/1*x0^1"), h("PI", 1, "1/1*x0^0"), h("PI", 1, "1/1*x0^1*x0^1"),
    h("PI", 1, "1/1*x1^1"), h("VF", 2, "E0:1/1*x0^1"), h("VF", 2, "E0:1/1*x0^1;E0:1/1*x1^1"), h("PH", 2, "1/1<=1/1"),
    h("OT", 2, "0,0,1"), h("OT", 2, "0,0,1,2"), h("PI", 1, "1/0*x0^1"), h("PI", 1, "1/1*x0^1||1/1"),
    h("PI", 1, "1/1*x0^1|"), h("PI", 1, "1/1*"), h("PI", 1, "1/1*x0^123456789012345678901234567890"),
    h("PI", 2, "123456789012345678901234567890/7*x0^1|1/3*x1^2"), (b"SKEL1" + bytes([2, 9]) + b"1/1*x0^1").hex(),
    (b"SKEL1" + bytes([2, 0])).hex(), (b"SKEL1" + bytes([6, 1])).hex(), (b"SKEL2" + bytes([2, 1]) + b"1/1*x0^1").hex(),
    h("PI", 1, "1/1*x0^1").upper(), h("PI", 1, "1/1*x0^1")[:-1], "", h("PI", 1, "1/1 *x0^1"),
    h("PI", 2, "1/1*x1^1*x0^2"), h("PI", 1, "2/4*x0^1|3/6"), h("VF", 2, "E1:1/1*x0^1;E0:2/1*x1^1"),
    h("PI", 1, "1/1*x-1^1"), h("PI", 1, "1/1*x0^-1"), h("IF", 1, ";;"), h("IF", 1, "0/1*x0^1"), h("VF", 2, "E0:;E2:"),
]


# ------------------------------------------------------------------------------------------------ comparison

def agree(ours, theirs):
    if "internal error" in theirs:
        return False
    return ours == theirs or (ours.startswith("ERROR\t") and theirs.startswith("ERROR\t"))


def rust_batch(cmd, lines):
    proc = subprocess.run(cmd, input="".join(x + "\n" for x in lines), capture_output=True, text=True)
    out = proc.stdout.split("\n")[:-1]
    if proc.returncode != 0 or len(out) != len(lines):
        raise RuntimeError(f"rust batch failed: exit {proc.returncode}, {len(out)} lines for {len(lines)}: "
                           f"{proc.stderr[-500:]}")
    return out


def sha256_file(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def run(args):
    cmd = shlex.split(args.rust)
    t0 = time.time()
    hashes = {                                                 # taken before the first case, so edits during a run show
        "spec_sha256": sha256_file(os.path.join(HERE, "..", "..", "docs", "umsd_skeleton_canonical_form_v1.1.md")),
        "harness_sha256": sha256_file(os.path.abspath(__file__)),
        "reference_sha256": sha256_file(K.__file__),
        "rust_binary_sha256": sha256_file(cmd[0]),
    }
    counts, shown = {}, []
    total_div = 0
    div_file = open(args.divergences, "w")

    def compare(items, ours, theirs):
        nonlocal total_div
        for (cls, idx, line), a, b in zip(items, ours, theirs):
            c = counts.setdefault(cls, {"cases": 0, "agree": 0, "both_error": 0})
            c["cases"] += 1
            if agree(a, b):
                c["agree"] += 1
                c["both_error"] += a.startswith("ERROR")
            else:
                total_div += 1
                rec = {"class": cls, "index": idx, "input_line": line, "python": a, "rust": b}
                if total_div <= 10_000:
                    div_file.write(json.dumps(rec) + "\n")
                if len(shown) < 50:
                    shown.append(rec)

    with Pool(max(1, os.cpu_count() or 1)) as pool:
        g_items = [("G", i, line) for i, line in enumerate(GRAMMAR)]
        compare(g_items, [K.batch_line(x[2]) for x in g_items], rust_batch(cmd, [x[2] for x in g_items]))
        stream = inputs(args.scale)
        while True:
            buf = [x for _, x in zip(range(CHUNK), stream)]
            if not buf:
                break
            lines = [x[2] for x in buf]
            theirs = rust_batch(cmd, lines)
            ours = pool.map(K.batch_line, lines, chunksize=256)
            compare(buf, ours, theirs)
            done = sum(v["cases"] for k, v in counts.items() if k != "G")
            print(f"{done} cases, {total_div} divergences, {time.time() - t0:.0f} s", flush=True)
    div_file.close()
    report = {
        "spec": "docs/umsd_skeleton_canonical_form_v1.1.md", **hashes,
        "rust_commit": args.rust_commit, "scale": args.scale,
        "seeds": {k: v[0] for k, v in CLASSES.items()},
        "registered_counts": {k: v[1] for k, v in CLASSES.items()},
        "counts": counts, "total_divergences": total_div, "divergences_shown": shown,
        "seconds": round(time.time() - t0, 1),
    }
    with open(args.report, "w") as f:
        json.dump(report, f, indent=1)
    print(json.dumps({k: report[k] for k in ("counts", "total_divergences", "seconds")}))
    return 0 if total_div == 0 else 1


# ------------------------------------------------------------------------------------------------ minimizing

def _split(line):
    data = bytes.fromhex(line)
    return data[5], data[6], data[7:].decode("ascii", "replace")


def _candidates(kb, n, body):
    """Smaller variants of one input (kind byte kb): a term, row or generator removed; the last variable dropped; a
    table entry set to 0; a coefficient made 1/1 or -1/1; an exponent lowered."""
    out = []
    if kb == 5:                                                # OT
        vals = body.split(",")
        out += [(kb, n, ",".join(vals[:i] + ["0"] + vals[i + 1:])) for i, v in enumerate(vals) if v != "0"]
        if n > 1:                                              # drop element n-1 (its products become 0)
            m = n - 1
            out.append((kb, m, ",".join("0" if int(vals[a * n + b]) == m else vals[a * n + b]
                                        for a in range(m) for b in range(m))))
        return out
    if kb == 4:                                                # PH
        rows = body.split(";") if body else []
        out += [(kb, n, ";".join(rows[:i] + rows[i + 1:])) for i in range(len(rows))]
        if n > 1:
            cut = []
            for r in rows:
                a, b = r.split("<=")
                a = a.split(",")[:-1]
                if any(x != "0/1" for x in a):
                    cut.append(",".join(a) + "<=" + b)
            out.append((kb, n - 1, ";".join(cut)))
    else:                                                      # VF (1), PI (2), IF (3)
        sep = "" if kb == 2 else ";"
        parts = [body] if kb == 2 else body.split(";")
        for p, part in enumerate(parts):
            label, rhs = part.split(":", 1) if kb == 1 else ("", part)
            terms = rhs.split("|") if rhs else []
            for t in range(len(terms)):
                new = (label + ":" if kb == 1 else "") + "|".join(terms[:t] + terms[t + 1:])
                out.append((kb, n, sep.join(parts[:p] + [new] + parts[p + 1:])))
            if kb == 3 and len(parts) > 1:
                out.append((kb, n, ";".join(parts[:p] + parts[p + 1:])))
        if n > 1:
            m = n - 1
            keep = lambda t: t and f"x{m}^" not in t
            if kb == 1:
                eqs = [e for e in parts if not e.startswith(f"E{m}:")]
                eqs = [e.split(":", 1)[0] + ":" + "|".join(t for t in e.split(":", 1)[1].split("|") if keep(t))
                       for e in eqs]
                out.append((kb, m, ";".join(eqs)))
            else:
                out.append((kb, m, sep.join("|".join(t for t in g.split("|") if keep(t)) for g in parts)))
    for c in COEF.finditer(body):
        out += [(kb, n, body[:c.start()] + rep + body[c.end():]) for rep in ("1/1", "-1/1") if c.group(0) != rep]
    for e in re.finditer(r"\^(\d+)", body):
        if int(e.group(1)) > 1:
            out.append((kb, n, body[:e.start()] + f"^{int(e.group(1)) - 1}" + body[e.end():]))
    return out


def minimize(args):
    cmd = shlex.split(args.rust)
    line = args.line

    def divergent(lines):
        theirs = rust_batch(cmd, lines)
        return [not agree(K.batch_line(x), t) for x, t in zip(lines, theirs)]

    if not divergent([line])[0]:
        raise SystemExit("the given line does not diverge")
    while True:
        kb, n, body = _split(line)
        cands = sorted({(b"SKEL1" + bytes([k, m]) + b.encode()).hex() for k, m, b in _candidates(kb, n, body)},
                       key=lambda x: (len(x), x))
        cands = [c for c in cands if len(c) <= len(line) and c != line]
        hits = [c for c, d in zip(cands, divergent(cands) if cands else []) if d]
        if not hits:
            break
        line = hits[0]
    kb, n, body = _split(line)
    print(json.dumps({"input_line": line, "kind_byte": kb, "n": n, "body": body,
                      "python": K.batch_line(line), "rust": rust_batch(cmd, [line])[0]}, indent=1))
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--rust", required=True)
    r.add_argument("--report", required=True)
    r.add_argument("--divergences", required=True)
    r.add_argument("--scale", type=float, default=1.0)
    r.add_argument("--rust-commit", default="")
    m = sub.add_parser("minimize")
    m.add_argument("--rust", required=True)
    m.add_argument("--line", required=True)
    args = ap.parse_args()
    return run(args) if args.cmd == "run" else minimize(args)


if __name__ == "__main__":
    raise SystemExit(main())
