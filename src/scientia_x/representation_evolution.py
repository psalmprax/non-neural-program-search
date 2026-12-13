"""Evolve an opt-in representation policy under paired discovery budgets.

Use the same Task and Generation splits as feature-ranking RSI. Only development
can propose edits and proof-backed maps. Promotion sees a frozen challenger.
Final audit outcomes cannot modify that challenger or supply training labels.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, replace
from hashlib import sha256
from itertools import islice
import json
from math import prod
from pathlib import Path
from time import monotonic_ns

from ._coordinate_edits import EDITS
from .api import discover, replay
from .discovery import PolynomialDiscovery
from .operation_memory import _bounded, _evidence
from .portfolio import DiscoveryBudget
from .proposers import DiscoveryProblem, _canonical_json, _problem_checkpoint_digest, _tuple_tree
from .self_improvement import Generation, _cpu, _pair


def _digest(obj):
    return sha256(_canonical_json(obj).encode()).hexdigest()


def _group(problem, tolerance):
    """Use training values only. IDs and holdout inputs are unavailable."""
    names, rows = problem.variable_names, problem.train_x
    if (tolerance or problem.metadata.get("missing") or len(names) > 16 or len(rows) > 256
            or any(int(v) != v for v in problem.train_y)
            or any(int(r[n]) != r[n] for r in rows for n in names)):
        return "numerical"
    sizes = [len({r[n] for r in rows}) for n in names]
    if (2 <= len(names) <= 6 and all(2 <= n <= 16 for n in sizes)
            and prod(sizes) == len(rows) == len({tuple(r[n] for n in names) for r in rows})):
        return "grid"
    if (len(names) <= 12 and all(y > 0 for y in problem.train_y)
            and all(r[n] > 0 for r in rows for n in names)):
        return "positive"
    return "integer"


_ARMS = {"integer": ("rdte",), "positive": ("rdte", "prime_exponents"),
         "grid": ("rdte", "tensor_factorization"), "numerical": ("science",)}


@dataclass(frozen=True)
class Policy:
    """Routing table, coordinate priorities and immutable polynomial sources."""

    routes: tuple = ()
    edits: tuple = EDITS
    sources: tuple = ()

    def _library(self):
        if (len(self.edits) != len(EDITS) or set(self.edits) != set(EDITS)
                or len(dict(self.routes)) != len(self.routes)
                or any(arm not in _ARMS.get(key, ()) for key, arm in self.routes)
                or len(self.sources) > 32):
            raise ValueError("invalid representation policy")
        engine = PolynomialDiscovery()
        # Apply the same proof checks as persistent operation memory.
        for source in self.sources:
            _, _, expr, _ = _evidence(*source, engine._verify, "rdte")
            engine._learn(expr)
        return engine

    def choose(self, problem, tolerance=0):
        group = _group(problem, tolerance)
        return dict(self.routes).get(group, _ARMS[group][0])

    def _request(self, problem, tolerance):
        # Extend a learned divisor preference only to integer tables where
        # gcd/lcm remain defined. The general valuation solver needs positivity.
        arm = self.choose(problem, tolerance)
        if (arm == "rdte" and dict(self.routes).get("positive") == "prime_exponents"
                and 2 <= len(problem.variable_names) <= 12 and _group(problem, tolerance) == "integer"
                and all(y >= 0 for y in problem.train_y)
                and any(row[n] <= 0 for row in problem.train_x for n in problem.variable_names)):
            return "signed_divisors"
        return arm

    def solve(self, problem, budget, evidence):
        """One autonomous decision and one frozen submission. No oracle."""
        strategy = self._request(problem, evidence.tolerance)
        return _solve(problem, evidence, budget, strategy, self.edits, self._library(), True)


def _solve(problem, evidence, budget, arm, edits, library, guarded):
    options = {"edits": list(edits)} if arm == "rdte" else {}
    if guarded and arm in ("tensor_factorization", "prime_exponents", "signed_divisors"):
        arm, options = "arbitrate", {"preferred": arm, "edits": list(edits)}
    return discover(problem, budget, evidence, strategy=arm, library=library, options=options)


def _preflight(rounds, audit, previous):
    if not 1 <= len(rounds) <= 10 or not audit:
        raise ValueError("need 1–10 generations and an audit")
    # Include the fixed baseline, all frozen checkpoints and three ablations.
    calls = (len(rounds) + 4)*len(audit)
    for group in rounds:
        if not group.development or not group.promotion:
            raise ValueError("empty generation split")
        calls += 3*len(group.development) + 2*len(group.promotion)
    if calls > 1024:
        raise ValueError("experiment exceeds 1024 discovery calls")
    seen = set(previous)
    for split, training in [(g.development, True) for g in rounds] + [
            (g.promotion, False) for g in rounds] + [(audit, False)]:
        for task in split:
            train, evidence = task.training, task.evidence
            if (not isinstance(evidence.holdout, DiscoveryProblem) or evidence.calibration is not None
                    or (not training and evidence.reference is not None)):
                raise ValueError("use labelled splits and development-only references")
            if evidence.reference is not None:
                _bounded(evidence.reference, train.variable_names)
            key = _digest(["task", train.problem_id])
            if key in seen:
                raise ValueError("reused task ID")
            seen.add(key)
            for problem in (train, evidence.holdout):
                # Bind both the named and positional views so changing names
                # or reordering columns cannot trivially disguise reused rows.
                points = set()
                for names in (problem.variable_names, sorted(problem.variable_names)):
                    for row in problem.train_x:
                        xs = [int(row[n]) if int(row[n]) == row[n] else row[n] for n in names]
                        points.add(_digest(["point", xs]))
                if seen & points:
                    raise ValueError("overlapping inputs across splits")
                seen.update(points)
                if len(seen) > 32768:
                    raise ValueError("experiment exceeds input history limit")
    return sorted(seen)


def _trial(task, arm, edits, library, budget, *, guarded=False):
    train, evidence = task.training, task.evidence
    report = _solve(train, evidence, budget, arm, edits, library, guarded)
    if report.queries or report.status not in {
            "VALIDATED", "VALIDATION_FAILED", "NO_FIT", "UNSUPPORTED", "AMBIGUOUS",
            "INCONSISTENT", "REFUTED", "NONINTEGRAL_COEFFICIENTS", "UNRESOLVED_BUDGET",
            "UNSUPPORTED_PROOF"}:
        raise RuntimeError(f"incomplete {arm} trial {train.problem_id} ({report.status})")
    passed = report.status == "VALIDATED"
    if passed and not replay(train, evidence, report.certificate, report.digest, library=library):
        raise RuntimeError("independent replay failed")
    candidate = report.candidate
    preferred = arm
    if guarded and any(name == "rdte" for name, _ in report.trace):
        arm = "rdte"
    edit = candidate["parameters"].get("edit") if passed and arm == "rdte" else None
    attempts = sum(n for k, n in report.trace if k == "coordinate_trials")
    # Receipt salts and timings are intentionally excluded from reproducibility.
    receipt = _digest([_problem_checkpoint_digest(train), _problem_checkpoint_digest(evidence.holdout),
                       evidence.tolerance, evidence.reference, report.status, candidate, report.validation])
    row = dict(task=train.problem_id, strategy=arm, status=report.status,
               coordinate_trials=attempts, edit=edit, receipt=receipt)
    if preferred != arm:
        row["preferred"] = preferred
    source = None
    if passed and arm == "rdte" and evidence.reference is not None and report.validation["proof"]:
        try:
            program = _bounded(candidate["program"], train.variable_names)
        except ValueError:
            pass  # A valid expression may exceed memory's stricter size limit.
        else:
            if len(program) == 3:
                source = (train.problem_id, train.variable_names, program, _tuple_tree(evidence.reference))
    return row, source


def _propose(tasks, parent, budget):
    library = parent._library()
    trials, sources = [], []
    scores, edits = defaultdict(Counter), Counter()
    for task in tasks:
        key = _group(task.training, task.evidence.tolerance)
        for arm in _ARMS[key]:
            row, source = _trial(task, arm, parent.edits, library, budget)
            trials.append(row)
            if row["status"] == "VALIDATED":
                scores[key][arm] += 1
                if row["edit"]:
                    edits[row["edit"]] += 1
                if source is not None:
                    sources.append(source)
    routes = dict(parent.routes)
    for key, counts in scores.items():
        incumbent = routes.get(key, _ARMS[key][0])
        best = max(counts, key=counts.get)
        if counts[best] > counts[incumbent]:
            routes[key] = best
    order = tuple(sorted(parent.edits, key=lambda e: (e != "identity", -edits[e])))
    # Measure an edit-order change on the same development tasks with the
    # old library. New sources and changed routing cannot mask its losses.
    ranking = None
    if order != parent.edits:
        before = [row for row in trials if row["strategy"] == "rdte"]
        after = [_trial(t, "rdte", order, library, budget)[0] for t in tasks
                 if "rdte" in _ARMS[_group(t.training, t.evidence.tolerance)]]
        ranking = _compare(_summary(before), _summary(after))
        if not _promote(ranking):
            order = parent.edits
    added = tuple(sources[:32-len(parent.sources)])
    proposal = Policy(tuple(sorted(routes.items())), order, added + parent.sources)
    proposal._library()
    return proposal, trials, [s[0] for s in added], ranking


def _evaluate(tasks, policy, budget, guarded):
    library = policy._library()
    rows = []
    for task in tasks:
        choose = policy._request if guarded else policy.choose
        arm = choose(task.training, task.evidence.tolerance)
        row, _ = _trial(task, arm, policy.edits, library, budget, guarded=guarded)
        rows.append(row)
    return _summary(rows)


def _summary(rows):
    failed = [r["task"] for r in rows if r["status"] != "VALIDATED"]
    return dict(total=len(rows), solved=len(rows)-len(failed), failed=failed, rows=rows,
                coordinate_trials=sum(r["coordinate_trials"] for r in rows))


def _compare(before, after):
    pair = _pair(before, after)
    # Only compare counts where both arms ran the edited coordinate search.
    common = [(a, b) for a, b in zip(before["rows"], after["rows"])
              if a["status"] == b["status"] == "VALIDATED"
              and a["strategy"] == b["strategy"] == "rdte"
              and a["coordinate_trials"] and b["coordinate_trials"]]
    old = sum(a["coordinate_trials"] for a, _ in common)
    new = sum(b["coordinate_trials"] for _, b in common)
    pair.update(common=len(common), common_trials_before=old, common_trials_after=new,
                trial_ratio=old/new if new else None)
    return pair


def _promote(pair):
    old, new = pair["baseline"], pair["final"]
    # Cost-only promotions must use the same solvers and save work overall,
    # including failed trials. A switch of mathematical domain is not a saving.
    saving = (pair["common_trials_before"] > pair["common_trials_after"]
              and old["coordinate_trials"] > new["coordinate_trials"]
              and 20*new["coordinate_trials"] <= 19*old["coordinate_trials"]
              and all(a["strategy"] == b["strategy"] for a, b in zip(old["rows"], new["rows"])))
    return pair["losses"] == 0 and (pair["wins"] > 0 or saving)


@dataclass(frozen=True)
class Experiment:
    """Immutable replay archive. Keep the digest separate from the file."""

    archive: str

    @property
    def digest(self):
        return sha256(self.archive.encode()).hexdigest()

    @property
    def policy(self):
        record = json.loads(self.archive)
        if record["audit"]["losses"]:
            raise ValueError("audit regression prevents policy reuse")
        p = record["policy"]
        return Policy(**{k: _tuple_tree(v) for k, v in p.items()})

    @property
    def history(self):
        return tuple(json.loads(self.archive)["history"])

    @property
    def audit(self):
        return json.loads(self.archive)["audit"]

    def to_json(self):
        return self.archive

    def save(self, path):
        with Path(path).open("x", encoding="utf-8") as file:
            file.write(self.archive)
        return self.digest


def load(path, expected_digest):
    with Path(path).open(encoding="utf-8") as file:
        raw = file.read(8_388_609)
    run = Experiment(raw)
    if len(raw) > 8_388_608 or run.digest != expected_digest or json.loads(raw)["schema"] not in (1, 2):
        raise ValueError("invalid experiment digest or schema")
    run.policy._library()
    return run


def evolve(generations, audit, *, budget=DiscoveryBudget(), prior=None):
    """Propose on development, promote on fresh tasks, audit frozen snapshots.

    Pass a trusted, pinned prior experiment to resume on disjoint data. Audits
    cannot supply new operations or revise proposals. Search receives no oracle.
    """
    return _evolve(generations, audit, budget=budget, prior=prior, schema=2)


def _evolve(generations, audit, *, budget, prior, schema):
    if type(schema) is not int or schema not in (1, 2):
        raise ValueError("unsupported experiment schema")
    guarded = schema == 2
    wall, cpu = monotonic_ns(), _cpu()
    rounds = tuple(Generation(tuple(islice(g.development, 513)), tuple(islice(g.promotion, 513)))
                   for g in islice(generations, 11))
    audit = tuple(islice(audit, 513))
    previous = json.loads(prior.archive)["seen"] if prior else ()
    seen = _preflight(rounds, audit, previous)
    budget = replace(budget, max_queries=0)
    initial = prior.policy if prior else Policy()
    checkpoints, history = [initial], []
    calls = streak = longest = 0
    for i, group in enumerate(rounds):
        parent = checkpoints[-1]
        challenger, trials, additions, ranking = _propose(group.development, parent, budget)
        comparison = _compare(_evaluate(group.promotion, parent, budget, guarded),
                              _evaluate(group.promotion, challenger, budget, guarded))
        calls += len(trials) + 2*len(group.promotion)
        if ranking:
            calls += ranking["final"]["total"]
        promoted = _promote(comparison)
        streak = streak+1 if promoted else 0
        longest = max(longest, streak)
        selected = challenger if promoted else parent
        checkpoints.append(selected)
        history.append(dict(generation=i+1, development=trials, proposed_sources=additions,
                            routes=challenger.routes, edits=challenger.edits,
                            promotion=comparison, ranking=ranking,
                            promoted=promoted, checkpoint=_digest(asdict(selected)), calls=calls))

    # No proposal or promotion code runs after this point. Use a common blind
    # workload to measure marginal changes without feeding it back into search.
    results = [_evaluate(audit, policy, budget, guarded) for policy in checkpoints]
    final = checkpoints[-1]
    memory = _evaluate(audit, replace(initial, sources=final.sources), budget, guarded)
    routing = _evaluate(audit, replace(final, sources=initial.sources), budget, guarded)
    fixed = _evaluate(audit, replace(final, edits=initial.edits), budget, guarded)
    calls += (len(results)+3)*len(audit)
    paired = _compare(results[0], results[-1])
    curve = [dict(generation=0, calls=0, solved=results[0]["solved"])]
    for i, checkpoint in enumerate(history, 1):
        gained = results[i]["solved"] - results[i-1]["solved"]
        effort = checkpoint["calls"] - curve[-1]["calls"]
        curve.append(dict(generation=i, calls=checkpoint["calls"], solved=results[i]["solved"],
                          gain=gained, gain_per_call=gained/effort))
    fixed_pair = _compare(fixed, results[-1])
    paired.update(curve=curve, memory_only=memory, routing_only=routing, longest_streak=longest,
                  fixed_edits=fixed_pair,
                  coverage_gain_pp=100*(paired["wins"]-paired["losses"])/len(audit),
                  tenfold_fewer_trials=bool(fixed_pair["common"] and not fixed_pair["losses"]
                                           and fixed_pair["trial_ratio"] >= 10))
    archive = _canonical_json(dict(schema=schema, budget=asdict(budget), prior=prior.digest if prior else None,
                                   policy=asdict(final), seen=seen, history=history, audit=paired,
                                   calls=calls, cpu_us=_cpu()-cpu, wall_us=(monotonic_ns()-wall)//1000))
    if len(archive) > 8_388_608:
        raise ValueError("experiment archive too large")
    return Experiment(archive)


def verify_evolution(archive, expected_digest, generations, audit, *, prior=None):
    """Reconstruct every choice from the original splits under the pinned budget."""
    try:
        if (not isinstance(archive, str) or len(archive) > 8_388_608
                or sha256(archive.encode()).hexdigest() != expected_digest):
            return False
        saved = json.loads(archive)
        fresh = _evolve(generations, audit, budget=DiscoveryBudget(**saved["budget"]),
                        prior=prior, schema=saved["schema"])
        actual = json.loads(fresh.archive)
        for item in (actual, saved):
            del item["cpu_us"], item["wall_us"]
        return _canonical_json(actual) == _canonical_json(saved)
    except (ValueError, KeyError, TypeError, RecursionError, RuntimeError):
        return False
