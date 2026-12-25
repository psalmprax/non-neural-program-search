"""Opt-in synthetic exact-expression reuse study; not an optimizer default.

2026-12-25 research receipt (stage c0a9c83; CPython 3.12.16 on cloud CPU):
21 alternating paired rounds plus five warmups, including construction and
ranking. Confirmation speedups at intended 0/25/50/90% sharing:
0.467x / 0.560x / 0.722x / 1.270x. Tree peak allocations 66008 B;
shared 372628 / 311242 / 241722 / 124176 B. All eight panels preserved
bit patterns and rank order. Realized scalar-node counts are reported;
sharing labels denote intended repeated candidate fraction, not node fraction.
The >=1.20x at 50% and <=10% slowdown at 0% gates fail. No adoption.
Five focused unittest methods passed, comparing against actual production
evaluate_expression; four existing allocation test functions passed via
unittest exception-context harness (pytest absent). No CI certification.
Reproduce: PYTHONPATH=src python -m scientia_x.artcog_structure --study
Output includes raw timings, allocation peaks and fixed seeds. Shared host
contention was possible; timing is exploratory, not isolated hardware evidence.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import operator
import platform
import random
import statistics
import struct
import time
import tracemalloc

OPS = {"add": operator.add, "sub": operator.sub, "mul": operator.mul}

def _validate(expr):
    if not isinstance(expr, tuple) or not expr:
        raise ValueError("unsupported expression")
    op = expr[0]
    if op == "var" and len(expr) == 2 and type(expr[1]) is str:
        return
    if op == "const" and len(expr) == 2 and type(expr[1]) in (int, float):
        return
    if op in OPS and len(expr) == 3:
        _validate(expr[1]); _validate(expr[2]); return
    raise ValueError("unsupported expression")

def _value(expr, row):
    op = expr[0]
    if op == "var":
        return float(row[expr[1]])
    if op == "const":
        return float(expr[1])
    return _apply(op, _value(expr[1], row), _value(expr[2], row))

def _apply(op, a, b):
    value = OPS[op](a, b)
    if not math.isfinite(value):
        raise ArithmeticError("nonfinite expression result")
    return value

def _capture(call):
    try:
        return call()
    except (ArithmeticError, KeyError, ValueError) as e:
        # Match the production evaluator's failure categories.
        return ("error", type(e).__name__)

def _bits(value):
    return struct.pack(">d", value).hex() if type(value) is float else value

def evaluate_tree(programs, rows):
    """Plain tree baseline; no reordering, reassociation or folding."""
    programs, rows = tuple(programs), tuple(rows)
    for expr in programs:
        _validate(expr)
    return tuple(tuple(_capture(lambda: _value(expr,row)) for row in rows) for expr in programs)

def evaluate_shared(programs, rows, *, statistics_out=None):
    """Exact ordered DAG, cache lifetime one input batch only."""
    rows = tuple(rows)
    table, nodes, visits = {}, [], 0
    def intern(expr):
        nonlocal visits
        visits += 1
        if not isinstance(expr, tuple) or not expr:
            raise ValueError("unsupported expression")
        op = expr[0]
        if op == "var" and len(expr) == 2 and type(expr[1]) is str:
            key = (op, expr[1]); spec = expr
        elif op == "const" and len(expr) == 2 and type(expr[1]) in (int, float):
            value = expr[1]
            key = (op, type(value), struct.pack(">d", value) if type(value) is float else value)
            spec = expr
        elif op in OPS and len(expr) == 3:
            a,b = intern(expr[1]),intern(expr[2])
            key = (op,a,b); spec = key
        else:
            raise ValueError("unsupported expression")
        if key not in table:
            table[key] = len(nodes); nodes.append(spec)
        return table[key]
    roots = [intern(p) for p in programs]
    columns = []
    for node in nodes:
        op = node[0]
        if op in ("var", "const"):
            columns.append(tuple(_capture(lambda: _value(node,row)) for row in rows))
        else:
            def combine(a,b):
                if type(a) is tuple:
                    return a
                if type(b) is tuple:
                    return b
                return _capture(lambda: _apply(op,a,b))
            columns.append(tuple(combine(a,b) for a,b in zip(columns[node[1]],columns[node[2]])))
    if statistics_out is not None:
        statistics_out.update(tree_nodes=visits, unique_nodes=len(nodes),
                              cache_hits=visits-len(nodes), scalar_tree_nodes=visits*len(rows),
                              scalar_dag_nodes=len(nodes)*len(rows))
    return tuple(columns[i] for i in roots)

def _ranking(values, targets):
    def score(i):
        try:
            errors=[(x-y)**2 for x,y in zip(values[i],targets)]
            result=math.fsum(errors)
            return result if math.isfinite(result) else float("inf")
        except (TypeError, ArithmeticError, ValueError):
            return float("inf")
    return sorted(range(len(values)),key=lambda i:(score(i),i))

def _case(seed, sharing, count=32, rows_count=64):
    rng = random.Random(seed)
    # Distinct variable identities for the no-sharing control, even though
    # their distribution is identical. No target data in expressions/cache.
    def subtree(i):
        x=("var",f"x{i}"); y=("var",f"y{i}")
        return ("mul",("add",x,("const",i+0.125)),("sub",y,("const",i+0.375)))
    repeated=round(count*sharing)
    programs=tuple(("add",subtree(0 if i<repeated else i+1),("var",f"z{i}")) for i in range(count))
    rows=tuple({f"{axis}{i}":rng.uniform(-2,2) for axis in "xyz" for i in range(count+1)} for _ in range(rows_count))
    targets=tuple(rng.uniform(-1,1) for _ in rows)
    return programs, rows, targets

def study():
    records=[]
    for panel,seed in (("development",2512),("confirmation",98231)):
        for sharing in (0,.25,.5,.9):
            programs,rows,targets=_case(seed,sharing)
            info={}
            a=evaluate_tree(programs,rows)
            b=evaluate_shared(programs,rows,statistics_out=info)
            assert [[_bits(v) for v in x] for x in a]==[[_bits(v) for v in x] for x in b]
            assert _ranking(a,targets)==_ranking(b,targets)
            times=[[],[]]
            for i in range(26):
                for arm in (i%2,1-i%2):
                    start=time.perf_counter_ns()
                    val=(evaluate_tree,evaluate_shared)[arm](programs,rows)
                    _ranking(val,targets)
                    elapsed=time.perf_counter_ns()-start
                    if i>=5:
                        times[arm].append(elapsed)
            peaks=[]
            for arm in (evaluate_tree,evaluate_shared):
                tracemalloc.start()
                arm(programs,rows)
                peaks.append(tracemalloc.get_traced_memory()[1])
                tracemalloc.stop()
            ratio=statistics.median(times[0])/statistics.median(times[1])
            records.append(dict(panel=panel,seed=seed,sharing=sharing,ratio=ratio,
                input_id=hashlib.sha256(repr((programs,rows)).encode()).hexdigest(),
                tree_ns=times[0],shared_ns=times[1],tree_peak_bytes=peaks[0],shared_peak_bytes=peaks[1],
                parity=True,ranking=True,selected_id=_ranking(a,targets)[0],**info))
    confirm={r["sharing"]:r for r in records if r["panel"]=="confirmation"}
    verdict="supported" if confirm[.5]["ratio"]>=1.2 and confirm[0]["ratio"]>=1/1.1 else "not_supported"
    return dict(mode="synthetic_study",verdict=verdict,production_integration=False,
                environment=platform.platform(),python=platform.python_version(),
                source_base="c0a9c83b6b1d363054bd257118b197356130f4d6",records=records)

def self_test():
    expressions=(("sub",("var","x"),("const",-0.0)),("const",-0.0),("const",0.0))
    rows=({"x":-0.0},{"x":2.0})
    assert [[_bits(v) for v in x] for x in evaluate_tree(expressions,rows)]==[[_bits(v) for v in x] for x in evaluate_shared(expressions,rows)]
    return {"mode":"fixture","checks_passed":True}

def main():
    parser=argparse.ArgumentParser()
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--self-test",action="store_true")
    group.add_argument("--study",action="store_true")
    args=parser.parse_args()
    print(json.dumps(self_test() if args.self_test else study(),allow_nan=False))

if __name__=="__main__":
    main()
