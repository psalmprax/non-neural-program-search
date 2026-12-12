"""Acquisition-inclusive public inheritance controls, not blind science."""
import hashlib
import json
import os
import resource
import subprocess
import time
from .axiom_benchmark import Task
from .axiom_baselines import interpolate, evaluate

ARMS = ("primitive", "manual", "learned", "exact")
PROTOCOL = "AXIOM-X-INHERITANCE-DEVELOPMENT-002"

def fixtures():
    f = lambda x: x * (x + 1)
    for name, fn in (
        ("nested", lambda x: f(f(x))),
        ("shifted", lambda x: f(x) + 1),
        ("negated", lambda x: -f(x)),
        ("primitive", lambda x: x + 1),
        ("unrelated", lambda x: 7*x**4 - 3*x + 9),
    ):
        yield Task(name, 4, tuple((x, fn(x)) for x in range(-2, 3)),
                   tuple((x, fn(x)) for x in (3, 4, 5)))
    yield Task("insufficient", 4, ((0, 0), (1, 2)), ((3, 12),))
    yield Task("contradictory", 4, ((0, 0), (0, 1), (1, 2)), ((3, 12),))

def ast_value(expr, x):
    # Independent Python exact-integer execution, no native evaluator or target label.
    fuel = 128
    def visit(node):
        nonlocal fuel
        fuel -= 1
        if fuel < 0 or not isinstance(node, list) or not node:
            raise ValueError("invalid or over-budget expression")
        op = node[0]
        if op == "const" and len(node) == 2 and type(node[1]) is int:
            return node[1]
        if op == "var" and len(node) == 2 and type(node[1]) is int and node[1] == 0:
            return x
        if op == "neg" and len(node) == 2:
            return -visit(node[1])
        if op in ("add", "mul") and len(node) == 3:
            a, b = visit(node[1]), visit(node[2])
            return a + b if op == "add" else a * b
        raise ValueError("invalid expression")
    return visit(expr)

def cpu_ns():
    # Sequential benchmark only: cumulative CPU of this process and reaped children.
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    return time.process_time_ns() + round((child.ru_utime + child.ru_stime)*1e9)

def validate_tasks(tasks):
    if not 1 <= len(tasks) <= 64:
        raise ValueError("task budget")
    if len({t.name for t in tasks}) != len(tasks):
        raise ValueError("duplicate task IDs")
    for t in tasks:
        if t.degree != 4 or not 1 <= len(t.training) <= 4096 or not 1 <= len(t.evaluation) <= 4096:
            raise ValueError("invalid task bounds")
        if {x for x, _ in t.training} & {x for x, _ in t.evaluation}:
            raise ValueError("evaluation overlap")
        if any(type(x) is not int or type(y) is not int or max(abs(x), abs(y)) > 10**9
               for x, y in t.training + t.evaluation):
            raise ValueError("expected bounded exact integers")

def verify(task, predict):
    if predict is None:
        return "ABSTAIN"
    try:
        if not all(predict(x) == y for x, y in task.training):
            return "TRAINING_MISMATCH"
        return "EVALUATION_MATCH" if all(predict(x) == y for x, y in task.evaluation) else "EVALUATION_MISMATCH"
    except (ValueError, ArithmeticError, TypeError):
        return "VERIFICATION_ERROR"

def run_session(tasks, arm, binary=None):
    tasks = tuple(tasks)
    validate_tasks(tasks)
    if arm not in ARMS:
        raise ValueError("unknown arm")
    start, cpu = time.perf_counter_ns(), cpu_ns()
    rows = []
    if arm != "exact":
        if not binary:
            raise ValueError("native inheritance binary required")
        # No task IDs, degrees or evaluation observations go to native search.
        args = [binary, arm] + [",".join(f"{x}:{y}" for x,y in t.training) for t in tasks]
        result = json.loads(subprocess.run(args, capture_output=True, text=True,
                                          check=True, timeout=30).stdout)
        if len(result["tasks"]) != len(tasks):
            raise ValueError("native response cardinality mismatch")
        acquisition = result["acquisition_ns"]
        concept_count = result["concept_count"]
        for t, r in zip(tasks, result["tasks"]):
            admissible = (r["status"] == "CONSISTENT" and r["complete"]
                          and r["unresolved"] == 0 and r["survivors"] == 1
                          and r["expression"] is not None)
            pred = (lambda x: ast_value(r["expression"], x)) if admissible else None
            before = time.perf_counter_ns()
            verified = verify(t, pred)
            rows.append(dict(r, task=t.name, verification=verified,
                             verification_ns=time.perf_counter_ns()-before))
    else:
        acquisition, concept_count = 0, 0
        for t in tasks:
            before = time.perf_counter_ns()
            r = interpolate(t.training, degree=t.degree)
            search_ns = time.perf_counter_ns()-before
            pred = (lambda x: evaluate(r.coefficients, x)) if r.coefficients is not None else None
            before = time.perf_counter_ns()
            verified = verify(t, pred)
            rows.append(dict(task=t.name, status=r.status, search_ns=search_ns,
                             evaluations=r.evaluations, verification=verified,
                             verification_ns=time.perf_counter_ns()-before))
    total = time.perf_counter_ns()-start
    measured_cpu = cpu_ns()-cpu
    accounted = acquisition + sum(r["search_ns"]+r["verification_ns"] for r in rows)
    # The outer wall measurement includes startup, IPC, acquisition and verification.
    # Do not add internal durations to it; they are already included.
    if accounted > total:
        raise RuntimeError("inconsistent wall accounting")
    return dict(arm=arm, acquisition_ns=acquisition, concept_count=concept_count,
                total_wall_ns=total, total_cpu_ns=measured_cpu,
                cpu_scope="parent_and_reaped_children_serial",
                overhead_ns=total-accounted, peak_rss=None, energy_joules=None,
                tasks=rows)

def benchmark(binary, rounds=5):
    if type(rounds) is not int or not 1 <= rounds <= 21:
        raise ValueError("round budget")
    tasks = tuple(fixtures())
    runs = []
    for i in range(rounds):
        order = ARMS[i % len(ARMS):] + ARMS[:i % len(ARMS)]
        for arm in order:
            runs.append(dict(run_session(tasks, arm, binary), round=i))
    return dict(protocol=PROTOCOL, blind=False, source_provenance="public_hand_authored_expression_controls",
                fixture_sha256=hashlib.sha256(json.dumps(
                    [(t.name,t.degree,t.training,t.evaluation) for t in tasks]).encode()).hexdigest(),
                rounds=rounds, sessions=runs,
                limitations=["weak depth-2 native grammar", "source construction and human design costs not measured",
                             "degree ceiling supplied to interpolation", "no peak RSS or energy",
                             "finite evaluation is not theorem proof or scientific adjudication"])

if __name__ == "__main__":
    print(json.dumps(benchmark(os.environ["AXIOM_X_INHERITANCE"]), indent=2, allow_nan=False))
