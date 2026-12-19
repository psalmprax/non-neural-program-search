"""scripts/llm35/reexecute35.py reads the engine's programs back from their text exactly as run30.show wrote them."""
import ast
import os
import sys

import run30

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "llm35"))
import reexecute35  # noqa: E402


def test_engine_text_round_trips():
    ops = reexecute35.OPS
    progs = [
        (ops[("Left", 2)], [("in", 0), (ops[("Minus", 2)], [(ops[("Find", 2)], [("lit", "."), ("in", 0)]), ("lit", 1)])]),
        (ops[("Find", 3)], [("lit", "a'b"), ("in", 1), ("lit", -3)]),
        (ops[("Substitute", 4)], [("in", 0), ("lit", " "), ("lit", ""), ("lit", 2)]),
    ]
    for p in progs:
        assert reexecute35.engine_tree(ast.parse(run30.show(p), mode="eval").body) == p


def test_engine_right_checks_training_and_held_out():
    t = {"train_in": [["ann.lee"], ["bo.diaz"]], "train_out": ["ann", "bo"], "test_in": [["jo.k"]], "test_out": ["jo"]}
    assert reexecute35.engine_right("Left(in1, Minus(Find('.', in1), 1))", t)
    assert not reexecute35.engine_right("Left(in1, 3)", t)
    assert not reexecute35.engine_right(None, t)
