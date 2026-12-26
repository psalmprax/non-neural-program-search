"""Exact ordered expression evaluation with DAG liveness and fail-closed fallback.

Research-only. No production proposer or ranking policy is changed.
"""
from collections import Counter
import math
import struct
from .artcog_structure import OPS, evaluate_tree


def evaluate_live(programs, rows, *, statistics_out=None):
    programs, rows = tuple(programs), tuple(rows)
    memo, nodes, uses = {}, [], Counter()
    def intern(expr):
        if not isinstance(expr, tuple) or not expr:
            raise ValueError('unsupported expression')
        op = expr[0]
        if op == 'var' and len(expr) == 2 and type(expr[1]) is str:
            key = expr
        elif op == 'const' and len(expr) == 2 and type(expr[1]) in (int, float):
            v = expr[1]
            key = (op, type(v), struct.pack('>d', v) if type(v) is float else v)
        elif op in OPS and len(expr) == 3:
            key = (op, intern(expr[1]), intern(expr[2]))
        else:
            raise ValueError('unsupported expression')
        if key not in memo:
            memo[key] = len(nodes)
            if op in OPS:
                nodes.append(key)
                uses.update(key[1:])
            else:
                nodes.append(expr)
        return memo[key]
    roots = tuple(map(intern, programs))
    del memo  # interning metadata is not needed during column execution
    uses.update(roots)
    columns = {}
    max_live = 0
    try:
        for i, node in enumerate(nodes):
            op = node[0]
            if op == 'var':
                values = tuple(float(row[node[1]]) for row in rows)
            elif op == 'const':
                values = (float(node[1]),) * len(rows)
            else:
                a,b = node[1:]
                values = tuple(map(OPS[op], columns[a], columns[b]))
                if not all(map(math.isfinite, values)):
                    raise ArithmeticError('nonfinite expression result')
                max_live = max(max_live, len(columns) + 1)
                for j in (a,b):
                    uses[j] -= 1
                    if not uses[j]:
                        del columns[j]
                        del uses[j]
            columns[i] = values
            max_live = max(max_live, len(columns))
    except (ArithmeticError, KeyError, ValueError):
        # Preserve per-row left-to-right error categories, not just success values.
        if statistics_out is not None: statistics_out.update(route='tree_fallback')
        return evaluate_tree(programs, rows)
    if statistics_out is not None:
        statistics_out.update(route='live_dag', unique_nodes=len(nodes), peak_retained_columns=max_live)
    return tuple(columns[i] for i in roots)
