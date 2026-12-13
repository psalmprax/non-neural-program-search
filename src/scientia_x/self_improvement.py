"""Bounded experiments on how scientific discovery ranks intermediate features.

Only postfix formulas from _ranking can change. A fixed grader, replay check
and promotion rule stay outside the search. Development outcomes can update
the proposal policy. Promotion uses fresh tasks and the final audit runs once
on a frozen pair. Results never install a new default or modify source code.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from hashlib import sha256
from itertools import islice
import json
from random import Random
from time import monotonic_ns, process_time_ns

from ._ranking import HYBRID, OPERATORS, SIGNALS, validate_rule
from .api import Evidence, discover, replay
from .portfolio import DiscoveryBudget
from .proposers import DiscoveryProblem, _canonical_json, _problem_checkpoint_digest
from .science import ScienceOptions


@dataclass(frozen=True)
class Task:
    training: DiscoveryProblem
    evidence: Evidence


@dataclass(frozen=True)
class Generation:
    development: tuple[Task, ...]
    promotion: tuple[Task, ...]


@dataclass(frozen=True)
class Evolution:
    settings: dict
    rule: tuple[str, ...]
    history: tuple[dict, ...]
    audit: dict
    trials: int
    cpu_us: int
    wall_us: int

    def to_json(self):
        return _canonical_json(asdict(self))

    @property
    def digest(self):
        return sha256(self.to_json().encode()).hexdigest()


def _rule(ranking):
    if ranking == "hybrid":
        return HYBRID
    if ranking == "linear":
        return ("linear",)
    return validate_rule(ranking)


def _edits(rule):
    """Synthesize small local replacements, extensions and simplifications."""
    for i, token in enumerate(rule):
        signal = token in SIGNALS
        for other in SIGNALS if signal else OPERATORS:
            if other != token:
                yield ("signal" if signal else "operator"), rule[:i] + (other,) + rule[i+1:]
    if len(rule) <= 5:
        for signal in SIGNALS:
            if rule == (signal,):
                continue  # All operators are monotone in one repeated signal.
            for op in OPERATORS:
                yield "extend", (*rule, signal, op)
    if len(rule) > 1:
        for token in dict.fromkeys(rule):
            if token in SIGNALS:
                yield "simplify", (token,)


def _propose(parent, credits, count, rng):
    pool = list(_edits(parent))
    rng.shuffle(pool)

    def estimate(edit):
        wins, tried = credits.get(edit[0], (0, 0))
        return (wins + 1) / (tried + 2)

    # Keep one exploratory draw even if one mutation family dominates.
    return [pool[0], *sorted(pool[1:], key=estimate, reverse=True)[:count-1]]


def _preflight(rounds, audit, proposals):
    if not 1 <= len(rounds) <= 10 or not audit:
        raise ValueError("need 1–10 generations and a final audit")
    trials = 2*len(audit)
    for group in rounds:
        if not group.development or not group.promotion:
            raise ValueError("empty generation split")
        trials += (proposals + 1)*len(group.development) + 2*len(group.promotion)
    if trials > 1024:
        raise ValueError("experiment exceeds 1024 discovery calls")

    ids, points = set(), set()
    for split in [*(s for g in rounds for s in (g.development, g.promotion)), audit]:
        for task in split:
            train, evidence = task.training, task.evidence
            test = evidence.holdout
            if (not isinstance(test, DiscoveryProblem) or evidence.reference is not None
                    or evidence.calibration is not None):
                raise ValueError("paired trials require independent labelled tasks")
            if train.problem_id in ids:
                raise ValueError("reused task ID")
            ids.add(train.problem_id)
            for problem in (train, test):
                # Variable order, split IDs and target labels cannot disguise reuse.
                names = tuple(sorted(problem.variable_names))
                rows = {(names, tuple(r[n] for n in names)) for r in problem.train_x}
                if rows & points:
                    raise ValueError("overlapping inputs across experiment splits")
                points.update(rows)
    return trials


def _evaluate(tasks, rule, budget, options):
    failed, receipts = [], []
    screened = 0
    config = replace(options, ranking=rule)
    for task in tasks:
        train, evidence = task.training, task.evidence
        report = discover(train, budget, evidence, strategy="science", options=config)
        if report.queries or report.status not in {"VALIDATED", "VALIDATION_FAILED", "NO_FIT"}:
            # Timeouts or infrastructure failures must never count as a win.
            raise RuntimeError(f"incomplete trial {train.problem_id} ({report.status})")
        if report.status == "VALIDATED":
            if not replay(train, evidence, report.certificate, report.digest):
                raise RuntimeError(f"replay failed for {train.problem_id}")
            screened += report.candidate["parameters"]["features_screened"]
        else:
            failed.append(train.problem_id)
        # Bind the reproducible part of the receipt. Each sealed grader uses a
        # fresh salt, so comparing raw certificate hashes across runs would fail.
        payload = [_problem_checkpoint_digest(train), _problem_checkpoint_digest(evidence.holdout),
                   evidence.tolerance, report.status, report.candidate, report.validation]
        receipts.append(sha256(_canonical_json(payload).encode()).hexdigest())
    return dict(total=len(tasks), solved=len(tasks)-len(failed), failed=tuple(failed),
                screened=screened, receipts=tuple(receipts))


def _pair(before, after):
    left, right = set(before["failed"]), set(after["failed"])
    return dict(baseline=before, final=after, wins=len(left-right), losses=len(right-left))


def _better(pair):
    old, new = pair["baseline"], pair["final"]
    # Screening counts are available only for accepted results. Compare
    # them only when exactly the same tasks were solved.
    savings = old["screened"] > 0 and 20*new["screened"] <= 19*old["screened"]
    return not pair["losses"] and (pair["wins"] > 0 or savings)


def _cpu():
    import resource

    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    return process_time_ns()//1000 + round(1e6 * (children.ru_utime + children.ru_stime))


def evolve(generations, audit, *, budget=DiscoveryBudget(), options=ScienceOptions(),
           proposals=3, seed=0, adaptive=True) -> Evolution:
    """Compare ranking rules under identical per-trial caps, without an oracle.

    Supply distinct tasks for development, promotion and audit. Only development
    wins affect mutation preferences. Set adaptive=False for a fixed proposer.
    Use fresh data for each experiment. Timing includes discarded proposals,
    promotion, final evaluation and replay. No scientific accuracy is assumed
    beyond the tested workloads.
    """
    wall, cpu = monotonic_ns(), _cpu()
    if (type(seed) is not int or type(adaptive) is not bool
            or type(proposals) is not int or not 1 <= proposals <= 6):
        raise ValueError("expected integer seed, boolean adaptive and 1–6 proposals")
    if not options.invent or min(options.max_models, budget.max_models) < 8:
        raise ValueError("feature invention requires at least eight model slots")
    # Bound input consumption even for a lazy stream of experiments.
    rounds = tuple(Generation(tuple(islice(g.development, 513)), tuple(islice(g.promotion, 513)))
                   for g in islice(generations, 11))
    audit = tuple(islice(audit, 513))
    trials = _preflight(rounds, audit, proposals)
    budget = replace(budget, max_queries=0)
    settings = dict(schema=1, seed=seed, adaptive=adaptive, proposals=proposals,
                    budget=asdict(budget), options=asdict(options))
    initial = parent = _rule(options.ranking)
    history, credits = [], {}
    rng = Random(seed)

    for number, group in enumerate(rounds, 1):
        incumbent = _evaluate(group.development, parent, budget, options)
        evaluated = []
        for edit, rule in _propose(parent, credits, proposals, rng):
            outcome = _evaluate(group.development, rule, budget, options)
            comparison = _pair(incumbent, outcome)
            improved = _better(comparison)
            evaluated.append(dict(edit=edit, rule=rule, result=outcome, improved=improved))
            if adaptive:
                wins, tried = credits.get(edit, (0, 0))
                credits[edit] = (wins + int(improved), tried + 1)

        best = min(evaluated, key=lambda x: (not x["improved"], -x["result"]["solved"],
                                             x["result"]["screened"], len(x["rule"])))
        challenger = best["rule"]
        # Freeze the pair before revealing any promotion outcome.
        promotion = _pair(_evaluate(group.promotion, parent, budget, options),
                          _evaluate(group.promotion, challenger, budget, options))
        promoted = best["improved"] and _better(promotion)
        previous = parent
        if promoted:
            parent = challenger
        history.append(dict(generation=number, parent=previous, development=incumbent,
                            proposals=tuple(evaluated), challenger=challenger, promotion=promotion,
                            promoted=promoted, rule=parent, credits=dict(credits)))

    result = _pair(_evaluate(audit, initial, budget, options),
                   _evaluate(audit, parent, budget, options))
    return Evolution(settings, parent, tuple(history), result, trials, _cpu()-cpu,
                     (monotonic_ns()-wall)//1000)


def verify_evolution(archive, expected_digest, generations, audit):
    """Rebuild a pinned experiment from original tasks, ignoring timing noise."""
    if not isinstance(archive, str) or sha256(archive.encode()).hexdigest() != expected_digest:
        return False
    try:
        saved = json.loads(archive)
        settings = saved["settings"]
        fresh = evolve(generations, audit, budget=DiscoveryBudget(**settings["budget"]),
                       options=ScienceOptions(**settings["options"]), proposals=settings["proposals"],
                       seed=settings["seed"], adaptive=settings["adaptive"])
        actual = json.loads(fresh.to_json())
        for record in (saved, actual):
            del record["cpu_us"], record["wall_us"]
        return saved == actual
    except (KeyError, ValueError, TypeError, RecursionError, RuntimeError):
        return False
