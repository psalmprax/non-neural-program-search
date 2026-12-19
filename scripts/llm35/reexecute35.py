"""Runs again every program behind study 35's arms, from the collected rows: the model's code (behind the same
filter and limits, src/propose35.eval_all) and the engine's programs, parsed back from their text, on CrossBeam's task
files at the registered commit. Prints how many each arm gets right and every task where the rows disagree.

    python3 reexecute35.py <results/study35/rows.json> <crossbeam/data dir>
"""
import ast
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "src"))

import bustle  # noqa: E402
import propose35  # noqa: E402
import run30  # noqa: E402

OPS = {(o[0], len(o[1])): i for i, o in enumerate(bustle.OPS)}


def engine_tree(node):
    """run30.show's text back into a program tree (an operation is its name and its number of arguments)."""
    if isinstance(node, ast.Call):
        return (OPS[(node.func.id, len(node.args))], [engine_tree(a) for a in node.args])
    if isinstance(node, ast.Constant):
        return ("lit", node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub) and isinstance(node.operand, ast.Constant):
        return ("lit", -node.operand.value)
    if isinstance(node, ast.Name) and node.id.startswith("in"):
        return ("in", int(node.id[2:]) - 1)
    raise ValueError(f"not an engine program: {ast.dump(node)}")


def engine_right(text, t):
    if not text:
        return False
    tree = engine_tree(ast.parse(text, mode="eval").body)
    if not all(run30.ev(tree, list(row), filt=False) == o for row, o in zip(t["train_in"], t["train_out"])):
        return False
    outs = [run30.ev(tree, list(row), filt=False) for row in t["test_in"]]
    return all(v is not None for v in outs) and [str(v) for v in outs] == t["test_out"]


def code_right(code, t):
    if code is None:
        return False, False
    ev = propose35.eval_all(code, t["train_in"], t["train_out"], t["test_in"])
    return ev["passes"], propose35.is_right(ev["test"], t["test_out"])


def main():
    doc = json.load(open(sys.argv[1]))
    data = sys.argv[2]
    tasks = {t["name"]: t for t in bustle.load(os.path.join(data, "new", "new_benchmarks.json"))
             + bustle.load(os.path.join(data, "sygus", "sygus_benchmarks.json"))}
    right = {"L1": 0, "H": 0, "E": 0}
    differ = []
    for r in doc["rows"]:
        t, codes = tasks[r["name"]], doc["codes"].get(r["name"], {})
        l1 = code_right(codes.get("0"), t)[1]
        if r["source"].startswith("checked"):
            ok, h = code_right(codes.get(str(int(r["source"][len("checked"):]) - 1)), t)
            h = ok and h
        elif r["source"] in ("engine", "repaired"):
            h = engine_right((r["engine"] if r["source"] == "engine" else r["repair"])["text"], t)
        else:
            h = l1
        e = engine_right(r["engine"]["text"], t)
        for arm, v in (("L1", l1), ("H", h), ("E", e)):
            right[arm] += v
            if v != r["arms"][arm]:
                differ.append((r["name"], arm, v, r["arms"][arm]))
    print(json.dumps({"tasks": len(doc["rows"]), "right": right, "rows_disagree": differ}))


if __name__ == "__main__":
    main()
