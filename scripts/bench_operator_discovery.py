"""Compare calibrated operator learning, a bounded table, and uncalibrated search."""

import argparse
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import resource
from tempfile import TemporaryDirectory
from time import monotonic_ns

from operator_baselines import GP_SETTINGS, compile_tables, dense, gp, gp_setup, lookup_dense
from operator_challenges import suite
from scientia_x import DiscoveryBudget, DiscoveryProblem, discover, replay
from scientia_x.isolation import run_isolated
from scientia_x.lean_operator import render_operator
from scientia_x.operator_learning import OperatorLibrary, load
from scientia_x.proposers import _canonical_json, _problem_checkpoint_digest
from scientia_x.self_improvement import _cpu


def _clock():
    return _cpu(), monotonic_ns()


def _elapsed(start):
    return dict(cpu_us=_cpu()-start[0], wall_us=(monotonic_ns()-start[1])//1000)


def _digest(obj):
    return sha256(_canonical_json(obj).encode()).hexdigest()


def induction():
    """Only generation one receives a complete degree-seven design."""
    def first(x):
        return 5 + 2*x + 3*x*x + x**3

    def second(x):
        return 2*first(x)**2 - first(x) + 11

    def third(x):
        return (3*x+4)*second(x) + 7

    history = []
    library = OperatorLibrary()
    for i, (f, start, count) in enumerate(((first, 0, 10), (second, 12, 5), (third, 21, 5))):
        xs = range(start, start+count)
        sample = DiscoveryProblem(f"generation-{i}", ("t",), tuple({"t": x} for x in xs),
                                  tuple(f(x) for x in xs))
        clock = _clock()
        if i:
            # Remove the latest operator. Earlier sources alone must fail.
            try:
                OperatorLibrary(library.entries[:-1]).learn(sample)
            except ValueError as exc:
                if str(exc) != "no unique supported recovery operator":
                    raise
            else:
                raise RuntimeError("operator did not require the previous generation")
        library = library.learn(sample)
        op = library.entries[-1]
        # Independent direct evaluation outside the calibration range.
        for x in range(31, 51):
            if sum(c*x**j for j, c in enumerate(op.coefficients)) != f(x):
                raise RuntimeError("incorrect operator extrapolation")
        history.append(dict(demonstrations=count, checked=20, derivation=op.derivation,
                            coefficients=op.coefficients, proof=op.proof_sha256,
                            work=op.work, **_elapsed(clock)))
    return history


def _solver(arm, task, budget, state):
    training, evidence = task.training, task.evidence
    if arm in ("operator", "inverse"):
        options = state.options() if arm == "operator" else {}
        report = discover(training, budget, evidence, strategy=arm, options=options)
        if report.queries or report.status not in {
                "VALIDATED", "VALIDATION_FAILED", "UNRESOLVED_BUDGET", "NO_FIT"}:
            raise RuntimeError(f"incomplete {arm} run ({report.status})")
        if report.certificate and not replay(training, evidence, report.certificate, report.digest):
            raise RuntimeError("candidate failed replay")
        return dict(status=report.status, work=dict(report.trace)[arm+"_work"],
                    peak_kib=report.peak_kib, candidate=_digest(report.candidate))

    fn = {"dense": dense, "gplearn": gp, "lookup": lookup_dense}[arm]
    args = (state,) if arm == "lookup" else ()
    metrics = {}

    def predict():
        return run_isolated(fn, training, evidence.holdout.train_x, *args, timeout=budget.max_seconds,
                            cpu_seconds=budget.cpu_seconds, memory_bytes=budget.memory_bytes,
                            output_bytes=budget.output_bytes, metrics=metrics)

    predicted = predict()
    status = "NO_FIT"
    if predicted is not None:
        status = "VALIDATED" if tuple(predicted) == evidence.holdout.train_y else "VALIDATION_FAILED"
        if status == "VALIDATED" and predict() != predicted:
            raise RuntimeError("external prediction replay failed")
    return dict(status=status, candidate=_digest(predicted), peak_kib=metrics["peak_kib"])


def _setup(arm, demos, archive, budget):
    if arm == "operator":
        learner = OperatorLibrary()
        for demo in demos:
            learner = learner.learn(demo, budget=budget)
        pin = learner.save(archive)
        return load(archive, pin), dict(digest=pin, proofs=[op.proof_sha256 for op in learner.entries])
    if arm == "lookup":
        tables = compile_tables(demos)
        if len(tables) != len(demos):
            raise RuntimeError("incomplete table calibration")
        return tables, dict(limit=1024, digest=_digest(tables))
    if arm == "gplearn":
        gp_setup()
        return None, GP_SETTINGS
    return None, {}


def _evaluate(arm, demos, audit, archive, budget):
    start = _clock()
    state, setup = _setup(arm, demos, archive, budget)
    overhead = _elapsed(start)
    rows = []
    for kind, task in audit:
        clock = _clock()
        row = _solver(arm, task, budget, state)
        rows.append(dict(kind=kind, task=task.training.problem_id, **row, **_elapsed(clock)))
    solved = [r["task"] for r in rows if r["kind"] == "transfer" and r["status"] == "VALIDATED"]
    false = [r["task"] for r in rows if r["kind"] != "transfer" and r["status"] == "VALIDATED"]
    return dict(solved=solved, false_accepts=false, rows=rows, setup=setup,
                overhead=overhead, total=_elapsed(start)), state


def run(seed, output, include_gp=True):
    start = _clock()
    demos, audit = suite(seed)
    binding = _digest([[_problem_checkpoint_digest(d) for d in demos],
                       [[k, _problem_checkpoint_digest(t.training), _problem_checkpoint_digest(t.evidence.holdout)]
                        for k, t in audit]])
    dataset = _elapsed(start)
    budget = DiscoveryBudget(max_queries=0, cpu_seconds=5, memory_bytes=4*1024**3, max_seconds=10)
    output.mkdir(parents=True, exist_ok=True)
    archive = output / "operators.json"
    arms = {}
    for arm in ("operator", "inverse", "dense", "lookup", "gplearn"):
        if arm == "gplearn" and not include_gp:
            continue
        arms[arm], state = _evaluate(arm, demos, audit, archive, budget)
        if arm == "operator":
            for i, op in enumerate(state.entries):
                (output/f"operator_{i}.lean").write_text(render_operator(op.coefficients), encoding="utf-8")
    learned = arms["operator"]
    if (len(learned["solved"]) != 9 or learned["false_accepts"]
            or [r["status"] for r in learned["rows"] if r["kind"] != "transfer"]
            != ["VALIDATION_FAILED", "NO_FIT"]):
        raise RuntimeError("operator challenge regression")
    lookup = arms["lookup"]
    delta = lookup["total"]["cpu_us"] - learned["total"]["cpu_us"]
    matched = lookup["solved"] == learned["solved"] and not lookup["false_accepts"]
    history = induction()
    peak = dict(parent_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                largest_child_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
    return dict(seed=seed, binding=binding, budget=asdict(budget), challenge_generation=dataset,
                arms=arms, induction=history, peak=peak, experiment=_elapsed(start),
                lookup_same_coverage=matched, cpu_saved_vs_lookup_us=delta if matched else None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42137)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--without-gp", action="store_true")
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        print(json.dumps(run(args.seed, args.output or Path(tmp), not args.without_gp), sort_keys=True))
