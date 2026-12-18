"""Reference-free discovery with disjoint final evaluation and bounded acquisition."""

from __future__ import annotations

from dataclasses import dataclass, replace
from itertools import islice
from math import comb, isfinite
from statistics import median
from time import monotonic
from typing import Callable, Mapping

from . import _grid
from ._scientific import fit_models
from ._sparse import SparseLimitExceeded, SparseLimits, prime_bases
from .discovery import PolynomialDiscovery, _execute, _integer
from .proposers import DiscoveryProblem, Expression, evaluate_expression, expression_text
from .residual import ResidualExpressionProposer
from .isolation import IsolationError, explain_unsupported, run_isolated
from .residual_adapter import ResidualEngine, ResidualReceipt
from .strategy_history import AcquisitionHistory, Decision
from .validation import SealedHoldout, ValidationReceipt, calibration_rank
from .stochastic_acquisition import Model, plan


@dataclass(frozen=True)
class DiscoveryBudget:
    """Independent limits. The wall clock is checked between fits and queries."""

    max_queries: int = 8
    max_coordinate: int = 1_000_000
    max_bits: int = 4096
    max_terms: int = 4
    max_degree: int = 12
    max_models: int = 17
    residual_work: int = 10_000
    transfer_attempts: int = 512
    max_seconds: float = 10.0
    metered_work: int = 10_000
    isolate_oracle: bool = False
    oracle_memory_bytes: int | None = None
    # Physical limits for each search and verification worker in discover().
    cpu_seconds: int | None = None
    memory_bytes: int | None = None
    output_bytes: int = 65536
    domain_work: int = 4096
    verifier_work: int = 1_000_000
    max_refinements: int = 2

    def __post_init__(self):
        for value, maximum in ((self.cpu_seconds, 86400), (self.memory_bytes, 2**63 - 1)):
            if value is not None and (type(value) is not int or not 1 <= value <= maximum):
                raise ValueError("invalid physical worker limit")
        if type(self.isolate_oracle) is not bool:
            raise ValueError("isolate_oracle must be boolean")
        if self.oracle_memory_bytes is not None and (
                not self.isolate_oracle or type(self.oracle_memory_bytes) is not int
                or not 1 <= self.oracle_memory_bytes < 2**63):
            raise ValueError("oracle memory requires an isolated oracle and positive byte limit")
        for name, lo, hi in (
            ("metered_work", 0, 200_000),
            ("max_queries", 0, 256), ("max_coordinate", 1, 2**53 - 1),
            ("max_bits", 1, 65536), ("max_terms", 1, 16), ("max_degree", 0, 64),
            ("max_models", 0, 1024), ("residual_work", 0, 10**8),
            ("transfer_attempts", 0, 100000),
            ("output_bytes", 1, 65536), ("domain_work", 1, 4096),
            ("verifier_work", 1, 10**8), ("max_refinements", 0, 8),
        ):
            n = getattr(self, name)
            if type(n) is not int or not lo <= n <= hi:
                raise ValueError(f"{name} must be an integer in [{lo}, {hi}]")
        if (type(self.max_seconds) not in (int, float)
                or not isfinite(self.max_seconds) or self.max_seconds <= 0):
            raise ValueError("max_seconds must be finite and positive")


@dataclass(frozen=True)
class ProbePolicy:
    """Compare buying a complete design with abstaining after passive search.

    Weights describe the caller's prior on successful recovery. Costs and
    failure penalty share one unit. No physical timing prior is inferred.
    """

    price: int
    failure_penalty: int
    success_weight: int
    failure_weight: int

    def __post_init__(self):
        for n in (self.price, self.failure_penalty, self.success_weight, self.failure_weight):
            if type(n) is not int or not 1 <= n <= 10**6:
                raise ValueError("positive integer policy parameters up to 10**6 required")

    def buy(self, count: int) -> bool:
        # The two actions share a unit dispatch cost. The ordinary arm buys
        # the missing measurements. Compact closes the job without a fit.
        cost = 1 + self.price * count
        active = ((cost, True, self.success_weight), (cost, False, self.failure_weight))
        model = Model([(1, active, ((1, False, 1),), ((1, "unused", 1),))],
                      failure_penalty=self.failure_penalty)
        return plan(model, jobs=1)["action"] == "ordinary"


@dataclass(frozen=True)
class PortfolioResult:
    status: str
    strategy: str | None
    family: str | None
    formula: str | None
    program: Expression | None
    predict: Callable[[Mapping[str, float]], float | int] | None
    max_error: float | None
    probes: tuple[tuple[int, ...], ...]
    trace: tuple[tuple[str, str], ...]
    decision: Decision | None = None
    worker: ResidualReceipt | None = None
    validation: ValidationReceipt | None = None
    radius: float | None = None

    def interval(self, row):
        """Split conformal interval for a future exchangeable observation."""
        if self.predict is None or self.radius is None:
            raise ValueError("no calibrated prediction")
        center = self.predict(row)
        return center - self.radius, center + self.radius

    @property
    def queries(self) -> int:
        return len(self.probes)


def _designs(width, budget, limits):
    """Plan the complete footprint before paying for even the first label."""
    bases = prime_bases(width)
    path = [(1,) * width]
    try:
        for _ in range(2 * budget.max_terms - 1):
            path.append(limits.advance(path[-1], bases))
    except SparseLimitExceeded:
        pass
    else:
        yield "sparse", tuple(path)
    d = budget.max_degree
    if (d <= 8 and comb(width + d, d) <= 256 and (d + 1)//2 <= budget.max_coordinate
            and ((d + 1)//2).bit_length() <= budget.max_bits):
        yield "grid", _grid.points(width, d, cap=256)


def _numerical_candidates(problem, budget, library, checkpoint):
    # Reserve at least half the fits for the original variables. Project
    # only proved operations, then refit a fresh model on the new task.
    count = min(budget.transfer_attempts, budget.max_models // 10)
    operations = list(islice(library._instances(problem.variable_names), count))
    per_op = budget.max_models // (2 * len(operations)) if operations else 0
    base = budget.max_models - per_op * len(operations)
    for model in fit_models(problem, max_models=base):
        yield model, None
    for operation in operations:
        checkpoint()
        feature = expression_text(operation)

        def project(row, key=feature, op=operation):
            return {key: evaluate_expression(op, row)}

        try:
            rows = tuple(map(project, problem.train_x))
        except ArithmeticError:
            continue
        projected = DiscoveryProblem(problem.problem_id, (feature,), rows, problem.train_y)
        for model in fit_models(projected, max_models=per_op):
            yield model, project


def _fit_scientific(problem, budget, library, checkpoint):
    best = None
    for model, project in _numerical_candidates(problem, budget, library, checkpoint):
        checkpoint()
        if model is None:
            continue
        def predict(row, fit=model, transform=project):
            return fit.predict(transform(row) if transform else row)

        try:
            errors = [abs(predict(row) - y)
                      for row, y in zip(problem.train_x, problem.train_y)]
        except (ValueError, ArithmeticError):
            continue
        # Rank on training data alone, with bounded influence from outliers.
        if not all(map(isfinite, errors)):
            continue
        scale = max(median(errors), 1e-14)
        loss = sum(min(e, 4 * scale) for e in errors) / len(errors)
        rank = (loss * (1 + model.complexity / len(errors)), model.complexity)
        if isfinite(loss) and (best is None or rank < best[0]):
            strategy = "transfer" if project else "scientific"
            best = rank, strategy, model, predict
    return best[1:] if best else None


class _Deadline(Exception):
    pass


@dataclass(frozen=True)
class _ReservedInputs:
    """Unlabelled rows reserved for the independent verifier."""

    variable_names: tuple[str, ...]
    target_name: str
    train_x: tuple
    metadata: Mapping


class DiscoveryPortfolio:
    """Select on training evidence, then evaluate one frozen model once.

    An absolute tolerance above zero enables noisy numerical fitting. Exact
    acquisition uses an integer oracle. No reference expression is accepted,
    and held-out success alone never extends the verified operation library.
    """

    def __init__(self, library: PolynomialDiscovery | None = None, *,
                 residual_engine: ResidualEngine | None = None):
        self.residual_engine = residual_engine
        self.library = library if library is not None else PolynomialDiscovery()

    def solve(self, problem: DiscoveryProblem, holdout: DiscoveryProblem | SealedHoldout | _ReservedInputs, *,
              oracle: Callable[[dict[str, int]], int] | None = None,
              tolerance: float = 0.0, budget: DiscoveryBudget = DiscoveryBudget(),
              policy: ProbePolicy | None = None, history: AcquisitionHistory | None = None,
              strategies: tuple[str, ...] | None = None,
              calibration: DiscoveryProblem | None = None, alpha: float = 0.1) -> PortfolioResult:
        """Run selected strategies and freeze one candidate before final grading.

        Supply independent calibration rows for a split conformal interval.
        Its marginal coverage assumes exchangeable observations. A sealed
        final split accepts a single prediction vector from the caller.
        """
        names = problem.variable_names
        if names != holdout.variable_names or problem.target_name != holdout.target_name:
            raise ValueError("holdout schema differs from training data")
        reserved_cap = 8192 if isinstance(holdout, _ReservedInputs) else 4096
        if len(names) > 64 or len(problem.train_y) > 4096 or len(holdout.train_x) > reserved_cap:
            raise ValueError("at most 64 variables and 4096 rows per split")
        if type(tolerance) not in (float, int) or not isfinite(tolerance) or tolerance < 0:
            raise ValueError("invalid absolute tolerance")

        def points(data):
            return {tuple(row[n] for n in names) for row in data.train_x}

        reserved = points(holdout)
        if points(problem) & reserved:
            raise ValueError("training and holdout inputs overlap")
        if calibration is not None:
            if (calibration.variable_names != names or calibration.target_name != problem.target_name
                    or len(calibration.train_y) > 4096):
                raise ValueError("invalid calibration split")
            if points(calibration) & (reserved | points(problem)):
                raise ValueError("calibration inputs overlap")
            rank = calibration_rank(len(calibration.train_y), alpha)
            reserved.update(points(calibration))
        allowed = {"residual", "transfer", "metered", "sparse", "grid"}
        if strategies is not None:
            if tolerance or not strategies or not set(strategies) <= allowed:
                raise ValueError("strategies must name exact discovery engines")
            allowed = set(strategies)
        trace, probes = [], []
        decision = worker = validation = None
        deadline = monotonic() + budget.max_seconds
        limits = SparseLimits(budget.max_bits, budget.max_coordinate)

        def checkpoint():
            if monotonic() >= deadline:
                raise _Deadline

        def fail(reason):
            rejected = replace(worker, program=None) if worker else None
            return PortfolioResult(reason, None, None, None, None, None, None,
                                   tuple(probes), tuple(trace), decision, rejected, validation)

        def audit(strategy, family, formula, predict, program=None):
            nonlocal validation
            checkpoint()
            if isinstance(holdout, _ReservedInputs):
                return PortfolioResult("CANDIDATE", strategy, family, formula, program, None,
                                       None, tuple(probes), tuple(trace), decision, worker)
            radius = None
            try:
                if calibration is not None:
                    scores = sorted(abs(predict(r) - y)
                                    for r, y in zip(calibration.train_x, calibration.train_y))
                    if not all(map(isfinite, scores)):
                        return fail("CALIBRATION_FAILED")
                    radius = scores[rank - 1]
                predictions = [predict(r) for r in holdout.train_x]
                checkpoint()
                if isinstance(holdout, SealedHoldout):
                    validation = holdout.submit(predictions, exact=not tolerance,
                                                timeout=deadline - monotonic())
                    error = validation.max_error
                else:
                    error = max(abs(p - (y if tolerance else _integer(y)))
                                for p, y in zip(predictions, holdout.train_y))
                if not isfinite(error) or error > tolerance:
                    return fail("VALIDATION_FAILED")
            except TimeoutError:
                return fail("TIME_LIMIT")
            except (ArithmeticError, ValueError):
                return fail("VALIDATION_FAILED")
            checkpoint()
            return PortfolioResult("VALIDATED", strategy, family, formula, program, predict,
                                   error, tuple(probes), tuple(trace), decision, worker,
                                   validation, radius)

        try:
            if tolerance:
                fitted = _fit_scientific(problem, budget, self.library, checkpoint)
                if fitted is None:
                    return fail("NO_FIT")
                strategy, model, predict = fitted
                return audit(strategy, model.family, model.formula, predict)

            values = {}
            for row, y in zip(problem.train_x, problem.train_y):
                key = tuple(limits.check(_integer(row[n])) for n in names)
                value = limits.check(_integer(y))
                if values.setdefault(key, value) != value:
                    return fail("INCONSISTENT_DATA")

            def exact(strategy, program):
                def predict(row):
                    return _execute(program, row, limits)

                for key, y in values.items():
                    checkpoint()
                    if predict(dict(zip(names, key))) != y:
                        return None
                return audit(strategy, "polynomial", expression_text(program), predict, program)

            # Preflight a complete design. No label purchases during planning.
            actions = {}
            if len(values) >= 3 or oracle is None:
                if budget.residual_work:
                    actions["residual"] = ()
                if self.library.operations and budget.transfer_attempts:
                    actions["transfer"] = ()
            designs = sorted(_designs(len(names), budget, limits),
                             key=lambda pair: sum(x not in values for x in pair[1]))
            # Use already-paid measurements before launching a physical worker.
            actions.update((k, d) for k, d in designs if all(x in values for x in d))
            if (self.residual_engine is not None and budget.metered_work
                    and (len(values) >= 3 or oracle is None)):
                actions["metered"] = ()
            actions.update(designs)
            actions = {k: v for k, v in actions.items() if k in allowed}
            if not actions:
                return fail("RESOURCE_LIMIT")
            counts = {k: sum(x not in values for x in d) for k, d in actions.items()
                      if not reserved.intersection(d)
                      and sum(x not in values for x in d) <= (budget.max_queries if oracle else 0)}
            if history is not None and counts:
                decision = history.decide(problem.problem_id, counts, problem=problem)
                if not decision.order:
                    return fail("DECLINED_COST")
                actions = {k: actions[k] for k in decision.order}

            for strategy, design in actions.items():
                checkpoint()
                if strategy == "residual":
                    batch = ResidualExpressionProposer().propose(
                        problem, budget=4096, seed=0, work_budget=budget.residual_work)
                    trace.append((strategy, batch.stop_reason))
                    for item in batch.candidates:
                        if item.training_mse == 0:
                            result = exact(strategy, item.program)
                            if result is not None:
                                return result
                    continue
                if strategy in ("transfer", "metered"):
                    if strategy == "transfer":
                        candidate = self.library.solve(problem, max_nodes=3,
                                                       budget=budget.transfer_attempts)
                    else:
                        worker = self.residual_engine.propose(
                            problem, work_limit=budget.metered_work,
                            wall_ms=max(0, int((deadline - monotonic()) * 1000)))
                        candidate = worker
                    checkpoint()
                    trace.append((strategy, candidate.status))
                    if candidate.program is not None:
                        match = exact(strategy, candidate.program)
                        if match is not None:
                            return match
                        trace.append((strategy, "CONTRADICTED"))
                    continue
                missing = [x for x in design if x not in values]
                if reserved.intersection(missing):
                    trace.append((strategy, "RESERVED_INPUT"))
                    continue
                if len(missing) > budget.max_queries - len(probes):
                    trace.append((strategy, "QUERY_LIMIT"))
                    continue
                if missing and oracle is None:
                    trace.append((strategy, "INSUFFICIENT_DATA"))
                    continue
                if missing and policy is not None and not policy.buy(len(missing)):
                    trace.append((strategy, "DECLINED_COST"))
                    continue

                def measure(row):
                    checkpoint()
                    key = tuple(row[n] for n in names)
                    if key not in values:
                        if key not in missing or len(probes) >= budget.max_queries:
                            raise RuntimeError("unplanned query")
                        probes.append(key)
                        if budget.isolate_oracle:
                            remaining = deadline - monotonic()
                            if remaining <= 0:
                                raise _Deadline
                            value = run_isolated(oracle, dict(row), timeout=remaining,
                                                 memory_bytes=budget.oracle_memory_bytes)
                        else:
                            value = oracle(dict(row))
                        checkpoint()
                        if type(value) is not int:
                            raise ValueError("exact discovery needs an integer oracle")
                        values[key] = limits.check(value)
                    return values[key]

                if strategy == "sparse":
                    sparse = self.library.solve_sparse(
                        problem, oracle=measure, max_terms=budget.max_terms,
                        max_degree=budget.max_degree, max_queries=len(design),
                        max_coordinate=budget.max_coordinate, max_bits=budget.max_bits)
                    trace.append((strategy, sparse.status))
                    program = sparse.program
                else:
                    for key in missing:
                        measure(dict(zip(names, key)))
                    program = _grid.recover(names, budget.max_degree, values,
                                            max_bits=budget.max_bits)
                    trace.append((strategy, "RECOVERED" if program else "NO_FIT"))
                if program is not None:
                    result = exact(strategy, program)
                    if result is not None:
                        return result
                    trace.append((strategy, "CONTRADICTED"))
            return fail("NO_FIT" if any(reason in ("NO_FIT", "CONTRADICTED")
                                        for _, reason in trace) or trace[-1][0] == "residual"
                        else trace[-1][1])
        except IsolationError as exc:
            explain_unsupported(exc)
            return fail(exc.status)
        except _Deadline:
            return fail("TIME_LIMIT")
        except (SparseLimitExceeded, OverflowError):
            return fail("RESOURCE_LIMIT")
