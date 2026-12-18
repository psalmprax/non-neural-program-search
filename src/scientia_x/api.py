"""Bounded discovery, independent verification and offline certificate replay.

The solver, oracle and any registered fitters must be trusted. A certificate
digest should be retained separately. Keep the receipt opening private when
the held-out labels are sensitive. Replay never calls an acquisition oracle.
"""

from __future__ import annotations

from contextlib import nullcontext
from dataclasses import asdict, dataclass, replace
from hashlib import sha256
import json
import mmap
from math import isfinite
from time import monotonic

from . import _inverse, _operator, _rdte_core as rdte
from ._rdte_arithmetic import fit_arithmetic, verify_arithmetic
from ._rdte_tensor import fit_tensor, verify_tensor
from ._sparse import SparseLimits
from .discovery import PolynomialDiscovery, _counterexample, _execute, _integer
from .domains import DOMAINS, fit_domain
from .isolation import IsolationError, explain_unsupported, run_isolated
from ._structured_transport import run_request
from .portfolio import DiscoveryBudget, DiscoveryPortfolio, _ReservedInputs
from .proposers import (
    DiscoveryProblem, Expression, _canonical_json, _problem_checkpoint_digest,
    _tuple_tree, _plain_json, _freeze_json, expression_complexity, expression_text,
)
from .science import ScienceOptions, fit_science
from .validation import SealedHoldout, _encode, _error, calibration_rank
from .verification import _compile_expression, verify_polynomial_equivalence

SCHEMA_VERSION = 3
_EXACT = ("residual", "transfer", "metered", "sparse", "grid")
_REPRESENTATIONS = {"prime_exponents": (fit_arithmetic, verify_arithmetic),
                    "tensor_factorization": (fit_tensor, verify_tensor)}
STRATEGIES = ("auto", *_EXACT, "science", *DOMAINS, "rdte", "arbitrate", "inverse", "operator", *_REPRESENTATIONS)


@dataclass(frozen=True)
class Evidence:
    holdout: DiscoveryProblem | SealedHoldout
    tolerance: float = 0.0
    calibration: DiscoveryProblem | None = None
    alpha: float = 0.1
    reference: Expression | None = None


@dataclass(frozen=True)
class Report:
    status: str
    trace: tuple
    queries: int
    cpu_us: int
    peak_kib: int
    wall_us: int
    counterexamples: tuple
    certificate: str | None = None

    @property
    def digest(self):
        return sha256(self.certificate.encode()).hexdigest() if self.certificate else None

    @property
    def candidate(self):
        return json.loads(self.certificate)["candidate"] if self.certificate else None

    @property
    def validation(self):
        return json.loads(self.certificate)["validation"] if self.certificate else None


class StrategyRegistry:
    """Trusted deterministic fitters implement fit(problem, *, budget, options).

    Return None to abstain, or a model with predict(row), formula, family,
    JSON parameters and integer work_used. Replay needs the same registry.
    """

    def __init__(self):
        self._fitters = {}

    def register(self, name, fit):
        if (not isinstance(name, str) or not name.isidentifier() or name in STRATEGIES
                or name in self._fitters or not callable(fit)):
            raise ValueError("invalid or duplicate strategy")
        self._fitters[name] = fit


def _digest(value):
    return sha256(_canonical_json(value).encode()).hexdigest()


def _splits(problem, evidence):
    test, cal = evidence.holdout, evidence.calibration
    if (type(evidence.tolerance) not in (int, float) or not isfinite(evidence.tolerance)
            or evidence.tolerance < 0 or len(problem.variable_names) > 64):
        raise ValueError("invalid tolerance or width")
    reserved = set()
    for data in (problem, test, cal):
        if data is None:
            continue
        if (data.variable_names != problem.variable_names or data.target_name != problem.target_name
                or not 1 <= len(data.train_x) <= 4096):
            raise ValueError("invalid split size or schema")
        missing = {tuple(mask) for mask in data.metadata.get("missing", ())}
        points = {tuple(None if (i, n) in missing else r[n] for n in problem.variable_names)
                  for i, r in enumerate(data.train_x)}
        if points & reserved:
            raise ValueError("overlapping evidence")
        reserved.update(points)
    if cal:
        calibration_rank(len(cal.train_y), evidence.alpha)
    inputs = _ReservedInputs(test.variable_names, test.target_name, test.train_x,
                             {k: test.metadata[k] for k in ("units", "missing") if k in test.metadata})
    binding = dict(training=_problem_checkpoint_digest(problem),
                   calibration=_problem_checkpoint_digest(cal) if cal else None,
                   inputs=_digest([inputs.train_x, inputs.metadata]),
                   tolerance=evidence.tolerance, alpha=evidence.alpha,
                   reference=_digest(evidence.reference))
    return inputs, binding, reserved


def _fit(problem, strategy, options, budget, library, registry):
    if strategy == "science":
        if not budget.max_models:
            return None, None
        config = ScienceOptions(**{"max_models": min(128, budget.max_models), **options})
        if config.max_models > budget.max_models:
            config = replace(config, max_models=budget.max_models)
        model = fit_science(problem, config, library=library, transfer_attempts=budget.transfer_attempts)
        if model is None:
            return None, None
        params = dict(cv_error=model.cv_error, transferred=model.transferred)
        work = (config.folds + 1) * config.max_models
        if config.composition_slots:
            params.update(terms=model.terms, features_screened=model.features_screened)
            work += (config.folds + 1) * config.max_features
    else:
        if strategy in _REPRESENTATIONS:
            fit, _ = _REPRESENTATIONS[strategy]
            max_bits = 53 if strategy == "prime_exponents" else 512
            options = dict(options)
            options.setdefault("max_bits", min(max_bits, budget.max_bits))
            if options["max_bits"] > budget.max_bits:
                raise ValueError("representation exceeds arithmetic budget")
            model = fit(problem, budget=budget.domain_work, options=options)
        elif strategy in DOMAINS:
            model = fit_domain(problem, strategy, budget=budget.domain_work, options=options)
        else:
            model = registry._fitters[strategy](problem, budget=budget.domain_work, options=options)
        if model is None:
            return None, None
        params, work = model.parameters, model.work_used
        if type(work) is not int or not 1 <= work <= budget.domain_work:
            raise ValueError("invalid work receipt")
    return model, dict(strategy=strategy, formula=model.formula, family=model.family,
                       parameters=params, work_bound=work)


def _propose(problem, reserved, budget, strategy, options, portfolio, registry, oracle, history, policy, attempts):
    if strategy == "operator":
        return _operator.propose(problem, budget, options)
    if strategy == "inverse":
        return _inverse.propose(problem, budget, options)
    if strategy == "arbitrate":
        # One isolated proposal worker, one shared work cap and one submission.
        # Neither the label set nor the grader is available to this decision.
        first = options["preferred"]
        cap = budget.domain_work // 2
        signed = first == "signed_divisors"
        if signed:
            cap = min(cap, 256)
        trace = []
        if cap:
            _, candidate = _fit(problem, "prime_exponents" if signed else first,
                                {"signed_divisors": True} if signed else {}, replace(budget, domain_work=cap),
                                portfolio.library, registry)
            if candidate:
                return dict(status="CANDIDATE", candidate=candidate,
                            trace=[[first, "CANDIDATE"]], measurements=[])
            trace.append([first, "NO_FIT"])
        else:
            trace.append([first, "NO_BUDGET"])
        outcome = rdte.propose(problem, reserved, replace(budget, domain_work=budget.domain_work-cap),
                               {"edits": options["edits"]}, portfolio.library, None, None)
        outcome["trace"] = trace + outcome["trace"]
        return dict(outcome, measurements=[])
    if strategy not in ("auto", "rdte", *_EXACT):
        _, candidate = _fit(problem, strategy, options, budget, portfolio.library, registry)
        status = "CANDIDATE" if candidate else "NO_FIT"
        return dict(status=status, candidate=candidate, trace=[[strategy, status]], measurements=[])

    measurements = []

    def measure(row):
        point = [row[n] for n in problem.variable_names]
        # The count survives a killed worker, including a blocked first purchase.
        attempts[len(measurements)] = 1
        y = oracle(row)
        measurements.append([point, y])
        return y

    if strategy == "rdte":
        outcome = rdte.propose(problem, reserved, budget, options, portfolio.library,
                               measure if oracle is not None else None, policy)
        return dict(outcome, measurements=measurements)

    # The full proposal, including its oracle, already runs in a disposable process.
    proposal = portfolio.solve(
        problem, reserved, budget=replace(budget, isolate_oracle=False, oracle_memory_bytes=None),
        oracle=measure if oracle is not None else None, history=history, policy=policy,
        strategies=None if strategy == "auto" else (strategy,))
    candidate = None
    if proposal.status == "CANDIDATE":
        candidate = dict(strategy=proposal.strategy, formula=proposal.formula,
                         family=proposal.family, program=proposal.program)
    if proposal.worker and candidate and proposal.strategy == "metered":
        candidate["worker"] = asdict(replace(proposal.worker, program=None))
    return dict(status=proposal.status, candidate=candidate, trace=proposal.trace,
                measurements=measurements, decision=asdict(proposal.decision) if proposal.decision else None)


def _proof_work(expression, budget):
    """Bound intermediate term counts before expanding a polynomial product."""
    work = 0

    def terms(node):
        nonlocal work
        if not isinstance(node, (tuple, list)) or not node:
            raise ValueError("invalid proof term")
        if node[0] in ("const", "var") and len(node) == 2:
            if node[0] == "const" and (type(node[1]) is not int
                                       or node[1].bit_length() > budget.max_bits):
                raise ValueError("invalid proof constant")
            size = 1
        elif node[0] in ("add", "sub", "mul", "div") and len(node) == 3:
            left, right = terms(node[1]), terms(node[2])
            size = left * right if node[0] == "mul" else left + right
        else:
            raise ValueError("unsupported proof term")
        work += size
        return min(size, budget.verifier_work + 1)

    terms(expression)
    return work


def _verify(problem, inputs, cal, alpha, reference, candidate, samples, budget, options, library, registry):
    """Refit deterministic models or independently execute an exact AST."""
    strategy = candidate["strategy"]
    exact = strategy in _EXACT or strategy in ("rdte", "inverse", "operator")
    rows = len(problem.train_x) + len(inputs.train_x) + len(samples) + (len(cal.train_x) if cal else 0)
    proof = None
    warnings = set()

    def scale(row):
        return 1.0

    if exact:
        program = _tuple_tree(candidate["program"])
        work = expression_complexity(program) * rows
        if reference is not None:
            work += _proof_work(program, budget) + _proof_work(reference, budget)
        if strategy == "operator":
            work += expression_complexity(candidate["parameters"]["coordinate"]) * rows
        if strategy in ("inverse", "operator"):
            # Reproduce the derivation as well as independently executing the
            # result. Reserve work for a bounded refit before starting it.
            if samples or (strategy == "inverse" and not _inverse.check_candidate(
                    candidate, problem.variable_names, program)):
                return dict(status="REPLAY_MISMATCH")
            units = candidate["work_bound"]
            if type(units) is not int or not 1 <= units <= budget.domain_work:
                return dict(status="REPLAY_MISMATCH")
            work += units * len(problem.train_x)
            if work > budget.verifier_work:
                return dict(status="VERIFIER_LIMIT")
            solver = _inverse if strategy == "inverse" else _operator
            derived = solver.propose(problem, replace(budget, domain_work=units), options)
            if _digest(derived["candidate"]) != _digest(candidate):
                return dict(status="REPLAY_MISMATCH")
        if work > budget.verifier_work:
            return dict(status="VERIFIER_LIMIT")
        if strategy == "rdte" and not rdte.check_candidate(candidate, problem.variable_names, program):
            return dict(status="REPLAY_MISMATCH")
        if expression_text(program) != candidate["formula"]:
            return dict(status="REPLAY_MISMATCH")
        limits = SparseLimits(budget.max_bits, budget.max_coordinate)

        def predict(row):
            if strategy == "operator" and _execute(candidate["parameters"]["coordinate"], row, limits) < 0:
                raise ValueError("outside the certified natural-number domain")
            return _execute(program, row, limits)

        names = problem.variable_names
        for row, y in zip(problem.train_x, problem.train_y):
            if predict(row) != _integer(y):
                return dict(status="INCONSISTENT_DATA")
        for point, y in samples:
            if predict(dict(zip(names, point))) != y:
                return dict(status="INCONSISTENT_DATA")
        if reference is not None:
            check = verify_polynomial_equivalence(program, reference, variables=names)
            if check.status == "NOT_EQUIVALENT":
                poly = _compile_expression(program, names, {n: i for i, n in enumerate(names)})
                x, y = _counterexample(check, poly)
                return dict(status="REFUTED", witness=[x, y.numerator] if y.denominator == 1 else None)
            if check.status != "VERIFIED_EQUIVALENT":
                return dict(status="UNRESOLVED")
            proof = check.certificate_digest
    else:
        if reference is not None or samples:
            return dict(status="UNSUPPORTED_PROOF")
        work = candidate["work_bound"] + rows
        if work > budget.verifier_work:
            return dict(status="VERIFIER_LIMIT")
        model, descriptor = _fit(problem, strategy, options, budget, library, registry)
        if _digest(descriptor) != _digest(candidate):
            return dict(status="REPLAY_MISMATCH")
        if strategy in _REPRESENTATIONS:
            _, check = _REPRESENTATIONS[strategy]
            if not check(problem, candidate["parameters"], options=options):
                return dict(status="REPLAY_MISMATCH")
        predict = model.predict
        if strategy == "science":
            model.check_units(inputs)
            if cal:
                model.check_units(cal)
            scale = model.scale
            for row in inputs.train_x:
                warnings.update(model.warnings(row))
        elif any(predict(row) != y for row, y in zip(problem.train_x, problem.train_y)):
            return dict(status="INCONSISTENT_DATA")

    predictions = [predict(row) for row in inputs.train_x]
    if any(type(p) is int and p.bit_length() > budget.max_bits for p in predictions):
        return dict(status="RESOURCE_LIMIT")
    intervals = None
    if cal:
        rank = calibration_rank(len(cal.train_y), alpha)
        scores = sorted(abs(predict(r) - y) / scale(r) for r, y in zip(cal.train_x, cal.train_y))
        intervals = []
        for row, center in zip(inputs.train_x, predictions):
            radius = scores[rank - 1] * scale(row)
            intervals.append([center - radius, center + radius])
    return dict(status="CHECKED", proof=proof, exact=exact, predictions=predictions,
                intervals=intervals, warnings=sorted(warnings), work=work)

def _guarded(fn, args):
    try:
        return fn(*args)
    except (ArithmeticError, ValueError):
        return dict(status="INVALID_EVIDENCE", trace=[], measurements=[])



def _structured_problem(problem):
    if problem is None:
        return None
    if type(problem) is not DiscoveryProblem:
        raise IsolationError("UNSUPPORTED")
    return dict(problem_id=problem.problem_id, variable_names=problem.variable_names,
                target_name=problem.target_name, train_x=problem.train_x,
                train_y=problem.train_y, metadata=problem.metadata)


def _structured_inputs(inputs):
    if type(inputs) is not _ReservedInputs:
        raise IsolationError("UNSUPPORTED")
    return dict(variable_names=inputs.variable_names, target_name=inputs.target_name,
                train_x=inputs.train_x, metadata=inputs.metadata)


def _structured_library(library):
    if library is None:
        return None
    # Only the built-in in-memory library, not subclass behavior, callbacks
    # or external storage. Preserve insertion order of already admitted maps.
    if (type(library) is not PolynomialDiscovery
            or library.verification_timeout is not None
            or library.verification_memory_bytes is not None):
        raise IsolationError("UNSUPPORTED")
    if len(library._operations) > 4096:
        raise IsolationError("RESOURCE_LIMIT")
    return list(library._operations.items())


def _restore_structured_library(data):
    if data is None:
        return None
    if type(data) is not list or len(data) > 4096:
        raise ValueError("invalid library snapshot")
    library = PolynomialDiscovery()
    for template, params in data:
        template, params = _tuple_tree(template), tuple(params)
        if (not params or params != tuple(f"arg{i}" for i in range(len(params)))
                or len(params) > 64 or expression_complexity(template) > 63
                or template in library._operations):
            raise ValueError("invalid library template")
        library._operations[template] = params
    return library


def _structured_request(fn, args):
    """Assemble shallow stable views; the transport bounds their encoding.

    Only built-in no-callback operations, never final labels. Callers must
    not mutate the underlying inputs while preparing the wire request.
    """
    if fn is _propose:
        problem, reserved, budget, strategy, options, portfolio, registry, oracle, history, policy, _ = args
        if (strategy not in STRATEGIES or any(x is not None for x in
                (registry, oracle, history, policy, portfolio.residual_engine))):
            raise IsolationError("UNSUPPORTED")
        operation = "propose"
        data = dict(problem=_structured_problem(problem), inputs=_structured_inputs(reserved),
                    budget=asdict(budget), strategy=strategy, options=options,
                    library=_structured_library(portfolio.library))
    elif fn is _verify:
        problem, inputs, cal, alpha, reference, candidate, samples, budget, options, library, registry = args
        if registry is not None or candidate["strategy"] not in STRATEGIES:
            raise IsolationError("UNSUPPORTED")
        operation = "verify"
        data = dict(problem=_structured_problem(problem), inputs=_structured_inputs(inputs),
                    calibration=_structured_problem(cal), alpha=alpha, reference=reference,
                    candidate=candidate, samples=samples, budget=asdict(budget), options=options,
                    library=_structured_library(library))
    else:
        raise IsolationError("UNSUPPORTED")
    return dict(schema="scientia-structured-worker-v1", operation=operation,
                data=data)


def _structured_dispatch(operation, data):
    common = {"problem", "inputs", "budget", "options", "library"}
    extra = ({"strategy"} if operation == "propose" else
             {"calibration", "alpha", "reference", "candidate", "samples"})
    if operation not in ("propose", "verify") or type(data) is not dict or set(data) != common | extra:
        raise ValueError("invalid structured request")
    problem = DiscoveryProblem(**data["problem"])
    rows = data["inputs"]
    if set(rows) != {"variable_names", "target_name", "train_x", "metadata"}:
        raise ValueError("invalid reserved inputs")
    inputs = _ReservedInputs(tuple(rows["variable_names"]), rows["target_name"],
                             tuple(_freeze_json(r) for r in rows["train_x"]),
                             _freeze_json(rows["metadata"]))
    budget = DiscoveryBudget(**data["budget"])
    library = _restore_structured_library(data["library"])
    if operation == "propose":
        if data["strategy"] not in STRATEGIES:
            raise ValueError("unregistered strategy")
        # No oracle: no purchase attempts or inherited mmap state.
        args = (problem, inputs, budget, data["strategy"], data["options"],
                DiscoveryPortfolio(library), None, None, None, None, bytearray(1))
        return _guarded(_propose, args)
    if data["candidate"]["strategy"] not in STRATEGIES:
        raise ValueError("unregistered strategy")
    cal = DiscoveryProblem(**data["calibration"]) if data["calibration"] is not None else None
    args = (problem, inputs, cal, data["alpha"], _tuple_tree(data["reference"]),
            data["candidate"], data["samples"], budget, data["options"], library, None)
    return _guarded(_verify, args)


def _run(fn, *args, budget, deadline, usage, search=False, sealed=False):
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise IsolationError("TIME_LIMIT")
    memory = budget.memory_bytes
    if search and budget.oracle_memory_bytes:
        memory = min(memory or budget.oracle_memory_bytes, budget.oracle_memory_bytes)
    metrics = {}
    usage.append(metrics)
    if sealed:
        # A requested policy never falls back to trusted legacy callbacks.
        request = _structured_request(fn, args)
        return run_request(request, deadline=deadline, memory_bytes=memory,
                           cpu_seconds=budget.cpu_seconds, output_bytes=budget.output_bytes,
                           metrics=metrics, normalize_mappings=True, sealed=True)
    try:
        return run_isolated(_guarded, fn, args, timeout=remaining, memory_bytes=memory, metrics=metrics,
                            cpu_seconds=budget.cpu_seconds, output_bytes=budget.output_bytes)
    except IsolationError as exc:
        if exc.status != "UNSUPPORTED":
            raise
        legacy = exc
    # The legacy guard refused before executing the callable. Only the
    # fixed data-only built-ins can use a fresh interpreter.
    try:
        request = _structured_request(fn, args)
    except IsolationError as exc:
        if exc.status != "UNSUPPORTED":
            raise
        raise IsolationError("UNSUPPORTED", (
            f"{legacy.reason or 'The fork-based worker refused the request.'} Only built-in "
            "operations without your own oracle, registry, history, policy, residual engine "
            "or registered strategy can fall back to a fresh interpreter.")) from legacy
    return run_request(request, deadline=deadline, memory_bytes=memory,
                       cpu_seconds=budget.cpu_seconds, output_bytes=budget.output_bytes,
                       metrics=metrics, normalize_mappings=True)


def discover(problem: DiscoveryProblem, budget: DiscoveryBudget, evidence: Evidence, *,
             strategy="auto", options=None, oracle=None, library=None, residual_engine=None,
             history=None, policy=None, registry=None, sealed_worker=False) -> Report:
    """Freeze a single model before one-use grading. Only proofs allow refinement.

    Auto selects the exact portfolio at zero tolerance and cross-validated
    numerical models otherwise. Use a domain name for its specialized grammar.
    cpu_seconds and memory_bytes apply per worker, max_seconds to the whole run.
    sealed_worker is an opt-in post-import compute-only policy for fixed
    data-only built-ins, requiring explicit finite CPU and memory caps.
    No unsealed fallback; file-backed lazy imports may be refused. This
    runtime option does not change mathematical certificate semantics.
    """
    if type(sealed_worker) is not bool or (sealed_worker and
            (budget.cpu_seconds is None or budget.memory_bytes is None)):
        raise ValueError("sealed worker requires boolean policy and explicit CPU/memory limits")
    start = monotonic()
    deadline = start + budget.max_seconds
    inputs, binding, reserved = _splits(problem, evidence)
    if strategy == "auto" and evidence.tolerance:
        strategy = "science"
    if strategy not in STRATEGIES and (registry is None or strategy not in registry._fitters):
        raise ValueError("unregistered strategy")
    if isinstance(options, ScienceOptions):
        options = asdict(options)
    if strategy == "operator":
        _operator.validate_options(options)
    if strategy == "inverse":
        _inverse.bound_options(options)
    options = json.loads(_canonical_json(options or {}))
    if not isinstance(options, dict) or (strategy in ("auto", *_EXACT) and options):
        raise ValueError("invalid strategy options")
    if strategy in ("operator", "inverse") and oracle is not None:
        raise ValueError("inverse procedures require a fixed dataset")
    if strategy == "arbitrate":
        from ._coordinate_edits import EDITS
        if (set(options) != {"preferred", "edits"} or not isinstance(options["preferred"], str)
                or options["preferred"] not in (*_REPRESENTATIONS, "signed_divisors") or not isinstance(options["edits"], list)
                or any(e not in EDITS for e in options["edits"])
                or len(set(options["edits"])) != len(options["edits"]) or oracle is not None):
            raise ValueError("arbitration requires a fixed specialist and edit order without an oracle")
        if evidence.reference is not None:
            # Only the exact program arm can supply an identity certificate.
            strategy, options = "rdte", {"edits": options["edits"]}
    portfolio = DiscoveryPortfolio(library, residual_engine=residual_engine)
    rows = inputs.train_x + (evidence.calibration.train_x if evidence.calibration else ())
    forbidden = replace(inputs, train_x=rows)
    usage, trace, measurements, witnesses, decisions = [], [], [], [], []
    attempts = mmap.mmap(-1, max(1, budget.max_queries))

    def finish(status, certificate=None):
        return Report(status, tuple(map(tuple, trace)), sum(attempts[:]),
                      sum(m.get("cpu_us", 0) for m in usage),
                      max((m.get("peak_kib", 0) for m in usage), default=0),
                      int((monotonic() - start) * 1e6), _tuple_tree(witnesses), certificate)

    try:
        if strategy != "science" and any(d and d.metadata.get("missing")
                                         for d in (problem, evidence.holdout, evidence.calibration)):
            return finish("INVALID_EVIDENCE")
        training = problem
        for attempt in range(budget.max_refinements + 1):
            proposal = _run(_propose, training, forbidden, budget, strategy, options, portfolio,
                            registry, oracle if not attempt else None, history, policy, attempts,
                            deadline=deadline, budget=budget, usage=usage, search=True,
                            sealed=sealed_worker)
            trace.extend(proposal["trace"])
            measurements.extend(proposal["measurements"])
            if proposal.get("decision"):
                decisions.append(proposal["decision"])
            if proposal["status"] != "CANDIDATE":
                return finish(proposal["status"])
            candidate = proposal["candidate"]
            fit_options = options
            if strategy == "arbitrate":
                signed = options["preferred"] == "signed_divisors" and candidate["strategy"] == "prime_exponents"
                fit_options = {"signed_divisors": True} if signed else {}
            checked = _run(_verify, problem, inputs, evidence.calibration, evidence.alpha,
                           evidence.reference, candidate, measurements + witnesses, budget,
                           fit_options, library, registry, deadline=deadline, budget=budget, usage=usage,
                           sealed=sealed_worker)
            if checked["status"] == "CHECKED":
                break
            trace.append([candidate["strategy"], checked["status"]])
            if strategy in ("inverse", "operator") or not checked.get("witness"):
                return finish(checked["status"])
            point, y = checked["witness"]
            if tuple(point) in reserved or any(point == p for p, _ in measurements):
                return finish("REFUTED")
            witnesses.append([point, y])
            if attempt == budget.max_refinements or abs(y) >= 2**53:
                return finish("REFUTED")
            reserved.add(tuple(point))
            # Never repurchase evidence or use the holdout as a counterexample.
            samples = measurements + witnesses
            if any(abs(value) >= 2**53 for _, value in samples):
                return finish("RESOURCE_LIMIT")
            training = replace(problem, train_x=problem.train_x + tuple(
                dict(zip(problem.variable_names, p)) for p, _ in samples),
                train_y=problem.train_y + tuple(v for _, v in samples))

        final = evidence.holdout
        with (nullcontext(final) if isinstance(final, SealedHoldout) else SealedHoldout(final)) as grader:
            if monotonic() >= deadline:
                return finish("TIME_LIMIT")
            receipt = grader.submit(checked["predictions"], exact=checked["exact"],
                                    timeout=deadline - monotonic())
            if receipt.max_error > evidence.tolerance:
                return finish("VALIDATION_FAILED")
            certificate = _canonical_json(dict(
                schema=SCHEMA_VERSION, binding=binding, budget=asdict(budget), options=fit_options,
                candidate=candidate, validation=checked, measurements=measurements,
                witnesses=witnesses, trace=trace, decisions=decisions,
                receipt=asdict(receipt), opening=grader.opening))
        if len(certificate.encode()) > budget.output_bytes:
            return finish("RESULT_LIMIT")
        if monotonic() >= deadline:
            return finish("TIME_LIMIT")
        return finish("VALIDATED", certificate)
    except IsolationError as exc:
        explain_unsupported(exc)
        return finish(exc.status)
    except TimeoutError:
        return finish("TIME_LIMIT")
    except (ArithmeticError, ValueError):
        return finish("INVALID_EVIDENCE")
    finally:
        attempts.close()


def replay(problem: DiscoveryProblem, evidence: Evidence, certificate: str, expected_digest: str,
           *, library=None, registry=None) -> bool:
    """Recheck a pinned certificate against the owner's original labelled splits.

    Requires the original verified library for numerical transfer. Does not
    validate oracle provenance. Inverse procedures also replay their search.
    """
    try:
        if (not isinstance(certificate, str) or len(certificate) > 65536
                or sha256(certificate.encode()).hexdigest() != expected_digest
                or not isinstance(evidence.holdout, DiscoveryProblem)):
            return False
        record = json.loads(certificate)
        inputs, binding, _ = _splits(problem, evidence)
        if record["schema"] not in (1, 2, SCHEMA_VERSION) or record["binding"] != binding:
            return False
        # Version one predates autonomous features. Replay its original
        # learning rule even when the caller supplied no explicit options.
        if record["candidate"]["strategy"] == "science":
            if record["schema"] == 1:
                record["options"]["invent"] = False
            elif record["schema"] == 2:
                record["options"]["ranking"] = "linear"
        receipt = record["receipt"]
        labels = evidence.holdout.train_y
        commitment = sha256(bytes.fromhex(record["opening"]) + _encode(labels)).hexdigest()
        if receipt["commitment"] != commitment or receipt["rows"] != len(labels):
            return False
        budget = DiscoveryBudget(**record["budget"])
        checked = _run(_verify, problem, inputs, evidence.calibration, evidence.alpha,
                       evidence.reference, record["candidate"],
                       record["measurements"] + record["witnesses"], budget, record["options"],
                       library, registry, deadline=monotonic() + budget.max_seconds,
                       budget=budget, usage=[])
        if checked["status"] != "CHECKED" or _digest(checked) != _digest(record["validation"]):
            return False
        payload = _encode([checked["exact"], checked["predictions"]])
        if sha256(commitment.encode() + payload).hexdigest() != receipt["submission"]:
            return False
        error = max(_error(p, y, checked["exact"])
                    for p, y in zip(checked["predictions"], labels))
        return error == receipt["max_error"] and error <= evidence.tolerance
    except (ArithmeticError, AttributeError, KeyError, TypeError, ValueError, RecursionError, IsolationError):
        return False
