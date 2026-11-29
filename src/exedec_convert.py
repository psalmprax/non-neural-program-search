"""Study 24: read the DeepCoder test problems of the ExeDec repository (JSON lines) and write them in a neutral
form. Standard library only; the downloaded files are data and are only parsed here, strictly: anything that does
not match the expected shape stops the conversion with the file and line.

  python3 -I exedec_convert.py <folder with the six .jsonl files> <output.json>

Each line: {"index": i, "inputs": ["x0 = [ 1 2 ] | x1 = 3", ... one string per example], "outputs": ["[ 3 ]", ...],
"program": "x0 = INPUT | x1 = INPUT | x2 = Take x1 x0 | x3 = Map (+1) x2"}.
Output: a list of {"split", "index", "n_inputs", "ins" (per example, per input), "outs", "prog": [[operation,
lambda or null, [argument variable numbers]], ...]} plus a summary printed to the screen."""
import collections, json, os, re, sys

SPLITS = ["NONE", "LENGTH_GENERALIZATION", "COMPOSE_DIFFERENT_CONCEPTS", "SWITCH_CONCEPT_ORDER", "COMPOSE_NEW_OP", "ADD_OP_FUNCTIONALITY"]
INT = re.compile(r"^-?\d+$")
VAR = re.compile(r"^x(\d+)$")
OPS1 = {"Head", "Last", "Minimum", "Maximum", "Reverse", "Sort", "Sum"}          # one list
OPS_NL = {"Take", "Drop", "Access"}                                               # number, list
OPS_LAM1 = {"Map", "Filter", "Count", "Scanl1"}                                   # lambda, list
OPS_LAM2 = {"ZipWith"}                                                            # lambda, list, list


def value(s, where):
    s = s.strip()
    if s.startswith("["):
        if not s.endswith("]"):
            raise ValueError(f"{where}: list not closed: {s!r}")
        toks = s[1:-1].split()
        if not all(INT.match(t) for t in toks):
            raise ValueError(f"{where}: not a list of integers: {s!r}")
        return [int(t) for t in toks]
    if not INT.match(s):
        raise ValueError(f"{where}: not an integer: {s!r}")
    return int(s)


def assignments(s, where):
    out = []
    for k, part in enumerate(s.split(" | ")):
        name, eq, rest = part.partition(" = ")
        m = VAR.match(name.strip())
        if not eq or not m or int(m.group(1)) != k:
            raise ValueError(f"{where}: expected 'x{k} = ...', got {part!r}")
        out.append(rest.strip())
    return out


def statement(rest, n_vars, where):
    toks = rest.split()
    op = toks[0]

    def var(t):
        m = VAR.match(t)
        if not m or int(m.group(1)) >= n_vars:
            raise ValueError(f"{where}: bad variable {t!r} in {rest!r}")
        return int(m.group(1))
    if op in OPS1 and len(toks) == 2:
        return [op, None, [var(toks[1])]]
    if op in OPS_NL and len(toks) == 3:
        return [op, None, [var(toks[1]), var(toks[2])]]
    if op in OPS_LAM1 and len(toks) == 3 and toks[1].startswith("(") and toks[1].endswith(")"):
        return [op, toks[1], [var(toks[2])]]
    if op in OPS_LAM2 and len(toks) == 4 and toks[1].startswith("(") and toks[1].endswith(")"):
        return [op, toks[1], [var(toks[2]), var(toks[3])]]
    raise ValueError(f"{where}: statement not understood: {rest!r}")


def main(folder, out_path):
    tasks, shapes = [], collections.Counter()
    for split in SPLITS:
        path = os.path.join(folder, split + ".jsonl")
        with open(path, encoding="utf-8") as fh:
            for ln, line in enumerate(fh, 1):
                where = f"{split}.jsonl line {ln}"
                d = json.loads(line)
                if set(d) != {"index", "inputs", "outputs", "program"}:
                    raise ValueError(f"{where}: unexpected keys {sorted(d)}")
                stmts = assignments(d["program"], where)
                n_in = sum(1 for s in stmts if s == "INPUT")
                if stmts[:n_in] != ["INPUT"] * n_in or n_in == 0:
                    raise ValueError(f"{where}: inputs are not the first statements")
                prog = [statement(s, n_in + j, where) for j, s in enumerate(stmts[n_in:])]
                for st in prog:
                    shapes[(st[0], st[1])] += 1
                if len(d["inputs"]) != len(d["outputs"]):
                    raise ValueError(f"{where}: {len(d['inputs'])} inputs for {len(d['outputs'])} outputs")
                ins = []
                for e, s in enumerate(d["inputs"]):
                    vals = [value(v, where) for v in assignments(s, where)]
                    if len(vals) != n_in:
                        raise ValueError(f"{where}: example {e} has {len(vals)} inputs, the program {n_in}")
                    ins.append(vals)
                outs = [value(s, where) for s in d["outputs"]]
                tasks.append({"split": split, "index": int(d["index"]), "n_inputs": n_in, "ins": ins, "outs": outs, "prog": prog})
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(tasks, fh)
    print(f"{len(tasks)} tasks written to {out_path}")
    print("operations and lambdas:", sorted((f"{o} {l}" if l else o, n) for (o, l), n in shapes.items()))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
