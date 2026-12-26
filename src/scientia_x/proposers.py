"""Independent, bounded non-neural scientific discovery proposers.

The proposer contract is deliberately separate from adjudication. Proposers
receive only a problem's training observations and return candidate programs
with candidate-count and deterministic static-work accounting plus provenance. They cannot update posterior
beliefs, write evidence, or certify their own discoveries.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from functools import lru_cache
import hashlib
import itertools
import math
import random
from types import MappingProxyType
from typing import Any, Mapping, Protocol, Sequence, runtime_checkable

from .core import Hypothesis

PROPOSER_API_VERSION = "scientia-x-proposer-v1"
DEFAULT_CONSTANTS = (-1, 0, 1)
DEFAULT_OPERATORS = ("add", "sub", "mul", "div")
WORK_UNIT_MODEL = "static_ast_nodes_times_training_rows_v1"
_COMMUTATIVE = frozenset(("add", "mul"))
_SYMBOLS = {"add": "+", "sub": "-", "mul": "*", "div": "/"}


class ProposerContractError(ValueError):
    """Invalid problem, resource budget, or proposer output."""


def _finite_real(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _plain_json(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {str(key): _plain_json(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_plain_json(item) for item in value]
    return value


def _freeze_json(value: Any) -> Any:
    if isinstance(value, dict):
        return MappingProxyType({key: _freeze_json(item) for key, item in value.items()})
    if isinstance(value, list):
        return tuple(_freeze_json(item) for item in value)
    return value


def _canonical_json(value: Any) -> str:
    try:
        import json
        return json.dumps(
            _plain_json(value), sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False,
        )
    except (TypeError, ValueError) as exc:
        raise ProposerContractError(f"value is not finite JSON data: {exc}") from exc


def _nonempty(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ProposerContractError(f"{label} must be a non-empty string")
    return value.strip()


Expression = tuple[Any, ...]


@dataclass(frozen=True)
class DiscoveryProblem:
    """A supervised scientific problem; no held-out observations are accepted."""

    problem_id: str
    variable_names: tuple[str, ...]
    train_x: tuple[Mapping[str, float], ...]
    train_y: tuple[float, ...]
    target_name: str = "y"
    metadata: Mapping[str, Any] | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "problem_id", _nonempty(self.problem_id, "problem_id"))
        object.__setattr__(self, "target_name", _nonempty(self.target_name, "target_name"))
        variables = tuple(_nonempty(name, "variable name") for name in self.variable_names)
        if not variables or len(set(variables)) != len(variables):
            raise ProposerContractError("variable_names must be non-empty and unique")
        if self.target_name in variables:
            raise ProposerContractError("target_name cannot also be an input variable")
        object.__setattr__(self, "variable_names", variables)

        rows = tuple(self.train_x)
        targets = tuple(self.train_y)
        if not rows or len(rows) != len(targets):
            raise ProposerContractError("training inputs and targets must have equal non-zero length")
        frozen_rows: list[Mapping[str, float]] = []
        expected = set(variables)
        for index, row in enumerate(rows):
            if not isinstance(row, Mapping) or set(row) != expected:
                raise ProposerContractError(
                    f"training row {index} must contain exactly {sorted(expected)}"
                )
            clean: dict[str, float] = {}
            for name in variables:
                value = row[name]
                if not _finite_real(value):
                    raise ProposerContractError(f"training input {name!r} must be finite")
                clean[name] = float(value)
            frozen_rows.append(MappingProxyType(clean))
        clean_targets: list[float] = []
        for index, value in enumerate(targets):
            if not _finite_real(value):
                raise ProposerContractError(f"training target {index} must be finite")
            clean_targets.append(float(value))
        object.__setattr__(self, "train_x", tuple(frozen_rows))
        object.__setattr__(self, "train_y", tuple(clean_targets))
        metadata = _plain_json(dict(self.metadata or {}))
        _canonical_json(metadata)
        object.__setattr__(self, "metadata", _freeze_json(metadata))


@dataclass(frozen=True)
class ExpressionCandidate:
    """One evaluated symbolic program and its training-only score."""

    candidate_id: str
    expression: str
    program: Expression
    variables: tuple[str, ...]
    expression_digest: str
    proposer_id: str
    problem_id: str
    training_mse: float
    complexity: int
    evaluation_index: int
    seed: int
    metadata: Mapping[str, Any]

    def to_hypothesis(self, *, prior: float = 1.0) -> Hypothesis:
        """Convert a proposal into a rival hypothesis; the prior remains caller-chosen."""
        provenance = {
            "source": "scientia_x.proposer",
            "proposer_api_version": PROPOSER_API_VERSION,
            "proposer_id": self.proposer_id,
            "problem_id": self.problem_id,
            "candidate_id": self.candidate_id,
            "expression": self.expression,
            "representation": _plain_json(self.program),
            "variables": list(self.variables),
            "expression_digest": self.expression_digest,
            "training_mse": self.training_mse,
            "complexity": self.complexity,
            "evaluation_index": self.evaluation_index,
            "seed": self.seed,
            "proposal_metadata": _plain_json(self.metadata),
        }
        return Hypothesis(
            self.candidate_id,
            f"{self.problem_id}: {self.expression}",
            prior,
            provenance,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "candidate_id": self.candidate_id,
            "expression": self.expression,
            "expression_digest": self.expression_digest,
            "representation": _plain_json(self.program),
            "proposer_id": self.proposer_id,
            "variables": list(self.variables),
            "problem_id": self.problem_id,
            "training_mse": self.training_mse,
            "complexity": self.complexity,
            "evaluation_index": self.evaluation_index,
            "seed": self.seed,
            "metadata": _plain_json(self.metadata),
        }


@dataclass(frozen=True)
class ProposalBatch:
    api_version: str
    problem_id: str
    proposer_id: str
    seed: int
    evaluation_budget: int
    evaluations: int
    work_budget: int | None
    work_used: int
    work_unit_model: str
    stop_reason: str
    candidates: tuple[ExpressionCandidate, ...]

    def __post_init__(self) -> None:
        if self.api_version != PROPOSER_API_VERSION:
            raise ProposerContractError("unsupported proposer API version")
        if self.evaluation_budget < 1 or not 0 <= self.evaluations <= self.evaluation_budget:
            raise ProposerContractError("proposal batch violates its evaluation budget")
        if isinstance(self.work_used, bool) or not isinstance(self.work_used, int) or self.work_used < 0:
            raise ProposerContractError("work_used must be a non-negative integer")
        if self.work_budget is not None and (
            isinstance(self.work_budget, bool)
            or not isinstance(self.work_budget, int)
            or self.work_budget < 1
            or self.work_used > self.work_budget
        ):
            raise ProposerContractError("proposal batch violates its static work budget")
        if self.work_unit_model != WORK_UNIT_MODEL:
            raise ProposerContractError("unsupported proposer work-unit model")
        if any(candidate.problem_id != self.problem_id for candidate in self.candidates):
            raise ProposerContractError("candidate belongs to a different problem")
        if any(candidate.proposer_id != self.proposer_id for candidate in self.candidates):
            raise ProposerContractError("candidate belongs to a different proposer")

    def to_dict(self) -> dict[str, Any]:
        """Return the complete immutable proposal batch for scientific memory."""
        return {
            "api_version": self.api_version,
            "problem_id": self.problem_id,
            "proposer_id": self.proposer_id,
            "seed": self.seed,
            "evaluation_budget": self.evaluation_budget,
            "evaluations": self.evaluations,
            "work_budget": self.work_budget,
            "work_used": self.work_used,
            "work_unit_model": self.work_unit_model,
            "stop_reason": self.stop_reason,
            "candidates": [candidate.to_dict() for candidate in self.candidates],
        }

    @property
    def hypotheses(self) -> tuple[Hypothesis, ...]:
        """Return the candidate hypotheses with explicit equal, unnormalised priors."""
        return tuple(candidate.to_hypothesis() for candidate in self.candidates)


@runtime_checkable
class DiscoveryProposer(Protocol):
    proposer_id: str

    def propose(
        self, problem: DiscoveryProblem, *, budget: int, seed: int,
        work_budget: int | None = None,
    ) -> ProposalBatch:
        """Generate programs within candidate-count and optional static-work budgets."""


def _leaf_nodes(problem: DiscoveryProblem, constants: Sequence[int]) -> tuple[Expression, ...]:
    leaves = [("var", name) for name in problem.variable_names]
    leaves.extend(("const", int(value)) for value in constants)
    return tuple(leaves)


def expression_text(expression: Expression) -> str:
    kind = expression[0]
    if kind == "var":
        return str(expression[1])
    if kind == "const":
        return str(expression[1])
    left = expression_text(expression[1])
    right = expression_text(expression[2])
    return f"({left} {_SYMBOLS[kind]} {right})"


def expression_complexity(expression: Expression) -> int:
    if expression[0] in ("var", "const"):
        return 1
    return 1 + expression_complexity(expression[1]) + expression_complexity(expression[2])


def expression_depth(expression: Expression) -> int:
    if expression[0] in ("var", "const"):
        return 0
    return 1 + max(expression_depth(expression[1]), expression_depth(expression[2]))


def evaluate_expression(expression: Expression, row: Mapping[str, float]) -> float:
    """Evaluate one expression; undefined or non-finite arithmetic fails closed."""
    kind = expression[0]
    if kind == "var":
        return float(row[expression[1]])
    if kind == "const":
        return float(expression[1])
    left = evaluate_expression(expression[1], row)
    right = evaluate_expression(expression[2], row)
    if kind == "add":
        result = left + right
    elif kind == "sub":
        result = left - right
    elif kind == "mul":
        result = left * right
    elif kind == "div":
        if right == 0.0:
            raise ArithmeticError("division by zero")
        result = left / right
    else:
        raise ProposerContractError(f"unsupported expression operator {kind!r}")
    if not math.isfinite(result):
        raise ArithmeticError("non-finite expression result")
    return result


def _training_mse(
    problem: DiscoveryProblem, expression: Expression,
    output_column: list[float] | None = None,
) -> float | None:
    errors: list[float] = []
    try:
        for row, expected in zip(problem.train_x, problem.train_y):
            predicted = evaluate_expression(expression, row)
            if output_column is not None:
                output_column.append(predicted)
            error = predicted - expected
            errors.append(error * error)
        mse = math.fsum(errors) / len(errors) if errors else math.inf
    except (ArithmeticError, KeyError, OverflowError, ValueError):
        return None
    return mse if math.isfinite(mse) else None


def _candidate(
    problem: DiscoveryProblem,
    proposer_id: str,
    expression: Expression,
    *,
    evaluation_index: int,
    seed: int,
    metadata: Mapping[str, Any] | None = None,
    output_column: list[float] | None = None,
) -> ExpressionCandidate | None:
    score = _training_mse(problem, expression, output_column)
    if score is None:
        return None
    text = expression_text(expression)
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    identity_digest = hashlib.sha256(
        (problem.problem_id + chr(0) + text).encode("utf-8")
    ).hexdigest()
    candidate_id = f"hyp-{identity_digest[:20]}"
    return ExpressionCandidate(
        candidate_id=candidate_id,
        expression=text,
        program=expression,
        variables=problem.variable_names,
        expression_digest=digest,
        proposer_id=proposer_id,
        problem_id=problem.problem_id,
        training_mse=score,
        complexity=expression_complexity(expression),
        evaluation_index=evaluation_index,
        seed=seed,
        metadata=_freeze_json(_plain_json(dict(metadata or {}))),
    )


def _ordered_candidates(
    candidates: Sequence[ExpressionCandidate],
) -> tuple[ExpressionCandidate, ...]:
    return tuple(sorted(candidates, key=lambda item: (
        item.training_mse, item.complexity, item.expression
    )))


def _batch(
    problem: DiscoveryProblem,
    proposer_id: str,
    seed: int,
    budget: int,
    evaluations: int,
    candidates: Sequence[ExpressionCandidate],
    *,
    work_budget: int | None,
    work_used: int,
    work_budget_exhausted: bool = False,
    search_space_exhausted: bool = False,
    attempt_limit_reached: bool = False,
) -> ProposalBatch:
    if work_budget_exhausted:
        stop_reason = "work_budget_exhausted"
    elif evaluations >= budget:
        stop_reason = "evaluation_budget_exhausted"
    elif search_space_exhausted:
        stop_reason = "search_space_exhausted"
    elif attempt_limit_reached:
        stop_reason = "search_attempt_limit_reached"
    else:
        stop_reason = "search_stopped"
    return ProposalBatch(
        PROPOSER_API_VERSION,
        problem.problem_id,
        proposer_id,
        seed,
        budget,
        evaluations,
        work_budget,
        work_used,
        WORK_UNIT_MODEL,
        stop_reason,
        _ordered_candidates(candidates),
    )


def _validated_budget(
    budget: int, seed: int, work_budget: int | None
) -> tuple[int, int, int | None]:
    if isinstance(budget, bool) or not isinstance(budget, int) or budget < 1:
        raise ProposerContractError("budget must be a positive integer")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ProposerContractError("seed must be an integer")
    if work_budget is not None and (
        isinstance(work_budget, bool)
        or not isinstance(work_budget, int)
        or work_budget < 1
    ):
        raise ProposerContractError("work_budget must be a positive integer when supplied")
    return budget, seed, work_budget


def _candidate_work_units(expression: Expression, problem: DiscoveryProblem) -> int:
    # Each AST node is charged once per training row, even when runtime
    # arithmetic would short-circuit. This is a deterministic static work proxy.
    return expression_complexity(expression) * len(problem.train_x)


def _validate_constants(constants: Sequence[int]) -> tuple[int, ...]:
    values = tuple(constants)
    if not values or any(isinstance(value, bool) or not isinstance(value, int) for value in values):
        raise ProposerContractError("constants must be a non-empty sequence of integers")
    if len(set(values)) != len(values):
        raise ProposerContractError("constants must be unique")
    return values


def _validate_operators(operators: Sequence[str]) -> tuple[str, ...]:
    values = tuple(operators)
    if not values or len(set(values)) != len(values) or any(
        item not in _SYMBOLS for item in values
    ):
        raise ProposerContractError("operators must be unique supported binary operators")
    return values


def _exact_size_expressions(
    problem: DiscoveryProblem,
    constants: tuple[int, ...],
    operators: tuple[str, ...],
    max_nodes: int,
) -> tuple[tuple[Expression, ...], ...]:
    """Build a bounded, canonical grammar ordered by expression node count."""
    leaves = _leaf_nodes(problem, constants)

    @lru_cache(maxsize=None)
    def exact(size: int) -> tuple[Expression, ...]:
        if size == 1:
            return leaves
        if size < 1 or size % 2 == 0 or size > max_nodes:
            return ()
        unique: dict[str, Expression] = {}
        for left_size in range(1, size - 1, 2):
            right_size = size - 1 - left_size
            if right_size < 1:
                continue
            left_items = exact(left_size)
            right_items = exact(right_size)
            for operator in operators:
                for left in left_items:
                    for right in right_items:
                        if operator in _COMMUTATIVE and expression_text(left) > expression_text(right):
                            continue
                        expression = (operator, left, right)
                        unique[expression_text(expression)] = expression
        return tuple(unique[key] for key in sorted(unique))

    return tuple(exact(size) for size in range(1, max_nodes + 1, 2))


class ExhaustiveExpressionProposer:
    """Deterministic symbolic enumerator ordered by exact AST node count."""

    proposer_id = "symbolic-exhaustive-v1"

    def __init__(
        self,
        *,
        max_nodes: int = 5,
        constants: Sequence[int] = DEFAULT_CONSTANTS,
        operators: Sequence[str] = DEFAULT_OPERATORS,
    ) -> None:
        if isinstance(max_nodes, bool) or not isinstance(max_nodes, int) or max_nodes < 1 or max_nodes > 5 or max_nodes % 2 == 0:
            raise ProposerContractError("max_nodes must be an odd integer between 1 and 5")
        self.max_nodes = max_nodes
        self.constants = _validate_constants(constants)
        self.operators = _validate_operators(operators)

    def propose(
        self, problem: DiscoveryProblem, *, budget: int, seed: int,
        work_budget: int | None = None,
    ) -> ProposalBatch:
        budget, seed, work_budget = _validated_budget(budget, seed, work_budget)
        spaces = _exact_size_expressions(problem, self.constants, self.operators, self.max_nodes)
        seen: set[str] = set()
        candidates: list[ExpressionCandidate] = []
        evaluations = 0
        work_used = 0
        work_budget_exhausted = False
        exhausted = True
        for expressions in spaces:
            for expression in expressions:
                key = expression_text(expression)
                if key in seen:
                    continue
                cost = _candidate_work_units(expression, problem)
                if work_budget is not None and work_used + cost > work_budget:
                    work_budget_exhausted = True
                    break
                seen.add(key)
                evaluations += 1
                work_used += cost
                item = _candidate(
                    problem, self.proposer_id, expression,
                    evaluation_index=evaluations, seed=seed,
                    metadata={"search": "size-ordered-exhaustive", "max_nodes": self.max_nodes},
                )
                if item is not None:
                    candidates.append(item)
                if evaluations >= budget:
                    exhausted = False
                    break
            if evaluations >= budget or work_budget_exhausted:
                break
        return _batch(
            problem, self.proposer_id, seed, budget, evaluations, candidates,
            work_budget=work_budget,
            work_used=work_used,
            work_budget_exhausted=work_budget_exhausted,
            search_space_exhausted=exhausted,
        )


def _random_leaf(rng: random.Random, leaves: Sequence[Expression]) -> Expression:
    return rng.choice(tuple(leaves))


def _random_tree(
    rng: random.Random,
    leaves: Sequence[Expression],
    operators: Sequence[str],
    *,
    max_depth: int,
) -> Expression:
    if max_depth <= 0 or rng.random() < 0.38:
        return _random_leaf(rng, leaves)
    return (
        rng.choice(tuple(operators)),
        _random_tree(rng, leaves, operators, max_depth=max_depth - 1),
        _random_tree(rng, leaves, operators, max_depth=max_depth - 1),
    )


def _tree_paths(expression: Expression, path: tuple[int, ...] = ()) -> tuple[tuple[int, ...], ...]:
    if expression[0] in ("var", "const"):
        return (path,)
    return (
        (path,)
        + _tree_paths(expression[1], path + (1,))
        + _tree_paths(expression[2], path + (2,))
    )


def _subtree(expression: Expression, path: tuple[int, ...]) -> Expression:
    current = expression
    for part in path:
        current = current[part]
    return current


def _replace_subtree(
    expression: Expression, path: tuple[int, ...], replacement: Expression
) -> Expression:
    if not path:
        return replacement
    branch = path[0]
    if branch == 1:
        return (expression[0], _replace_subtree(expression[1], path[1:], replacement), expression[2])
    if branch == 2:
        return (expression[0], expression[1], _replace_subtree(expression[2], path[1:], replacement))
    raise ProposerContractError("invalid expression path")


def _random_bounded_tree(
    rng: random.Random,
    leaves: Sequence[Expression],
    operators: Sequence[str],
    *,
    max_nodes: int,
) -> Expression:
    max_depth = max(0, (max_nodes - 1) // 2)
    for _ in range(20):
        candidate = _random_tree(rng, leaves, operators, max_depth=max_depth)
        if expression_complexity(candidate) <= max_nodes:
            return candidate
    return _random_leaf(rng, leaves)


def _mutate_tree(
    parent: Expression,
    rng: random.Random,
    leaves: Sequence[Expression],
    operators: Sequence[str],
    *,
    max_nodes: int,
) -> Expression:
    path = rng.choice(_tree_paths(parent))
    remaining_depth = max(0, (max_nodes - 1) // 2 - len(path))
    replacement = _random_tree(rng, leaves, operators, max_depth=remaining_depth)
    child = _replace_subtree(parent, path, replacement)
    if expression_complexity(child) > max_nodes:
        return _random_bounded_tree(rng, leaves, operators, max_nodes=max_nodes)
    return child


def _crossover_tree(
    first: Expression,
    second: Expression,
    rng: random.Random,
    leaves: Sequence[Expression],
    operators: Sequence[str],
    *,
    max_nodes: int,
) -> Expression:
    first_path = rng.choice(_tree_paths(first))
    second_path = rng.choice(_tree_paths(second))
    child = _replace_subtree(first, first_path, _subtree(second, second_path))
    if expression_complexity(child) > max_nodes:
        return _mutate_tree(first, rng, leaves, operators, max_nodes=max_nodes)
    return child


class RandomProgramProposer:
    """Seeded program sampler; a control for guided and exhaustive search."""

    proposer_id = "program-random-v1"

    def __init__(
        self,
        *,
        max_nodes: int = 5,
        constants: Sequence[int] = DEFAULT_CONSTANTS,
        operators: Sequence[str] = DEFAULT_OPERATORS,
    ) -> None:
        if isinstance(max_nodes, bool) or not isinstance(max_nodes, int) or max_nodes < 1 or max_nodes > 15 or max_nodes % 2 == 0:
            raise ProposerContractError("max_nodes must be an odd integer between 1 and 15")
        self.max_nodes = max_nodes
        self.constants = _validate_constants(constants)
        self.operators = _validate_operators(operators)

    def propose(
        self, problem: DiscoveryProblem, *, budget: int, seed: int,
        work_budget: int | None = None,
    ) -> ProposalBatch:
        budget, seed, work_budget = _validated_budget(budget, seed, work_budget)
        rng = random.Random(seed)
        leaves = _leaf_nodes(problem, self.constants)
        seen: set[str] = set()
        candidates: list[ExpressionCandidate] = []
        evaluations = 0
        work_used = 0
        attempts = 0
        work_budget_exhausted = False
        while evaluations < budget and attempts < budget * 40:
            attempts += 1
            expression = _random_bounded_tree(
                rng, leaves, self.operators, max_nodes=self.max_nodes
            )
            key = expression_text(expression)
            if key in seen:
                continue
            cost = _candidate_work_units(expression, problem)
            if work_budget is not None and work_used + cost > work_budget:
                work_budget_exhausted = True
                break
            seen.add(key)
            evaluations += 1
            work_used += cost
            item = _candidate(
                problem, self.proposer_id, expression,
                evaluation_index=evaluations, seed=seed,
                metadata={"search": "seeded-random-program-sampling", "max_nodes": self.max_nodes},
            )
            if item is not None:
                candidates.append(item)
        return _batch(
            problem, self.proposer_id, seed, budget, evaluations, candidates,
            work_budget=work_budget,
            work_used=work_used,
            work_budget_exhausted=work_budget_exhausted,
            attempt_limit_reached=evaluations < budget and not work_budget_exhausted,
        )


EVOLUTIONARY_CHECKPOINT_SCHEMA_VERSION = 1
EVOLUTIONARY_RNG_ID = "python-random-mt19937-v3"


def _tuple_tree(value: Any) -> Any:
    if isinstance(value, (tuple, list)):
        return tuple(_tuple_tree(item) for item in value)
    return value


def _problem_checkpoint_digest(problem: DiscoveryProblem) -> str:
    payload = {
        "problem_id": problem.problem_id,
        "variable_names": list(problem.variable_names),
        "train_x": [_plain_json(dict(row)) for row in problem.train_x],
        "train_y": list(problem.train_y),
        "target_name": problem.target_name,
        "metadata": _plain_json(problem.metadata),
    }
    return hashlib.sha256(_canonical_json(payload).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class EvolutionarySearchCheckpoint:
    """Serializable, problem-bound snapshot of an evolutionary search process."""

    proposer_id: str
    problem_id: str
    problem_digest: str
    configuration_digest: str
    seed: int
    rng_algorithm: str
    rng_state: tuple[Any, ...]
    seen_expressions: tuple[Expression, ...]
    population: tuple[tuple[float, Expression], ...]
    pending_expression: Expression | None
    total_evaluations: int
    total_work_units: int
    total_attempts: int
    total_attempt_allowance: int
    checkpoint_digest: str

    def _payload(self) -> dict[str, Any]:
        return {
            "schema_version": EVOLUTIONARY_CHECKPOINT_SCHEMA_VERSION,
            "proposer_id": self.proposer_id,
            "problem_id": self.problem_id,
            "problem_digest": self.problem_digest,
            "configuration_digest": self.configuration_digest,
            "seed": self.seed,
            "rng_algorithm": self.rng_algorithm,
            "rng_state": _plain_json(self.rng_state),
            "seen_expressions": [
                _plain_json(expression) for expression in self.seen_expressions
            ],
            "population": [
                {
                    "training_mse": score,
                    "expression": _plain_json(expression),
                }
                for score, expression in self.population
            ],
            "pending_expression": (
                None if self.pending_expression is None
                else _plain_json(self.pending_expression)
            ),
            "total_evaluations": self.total_evaluations,
            "total_work_units": self.total_work_units,
            "total_attempts": self.total_attempts,
            "total_attempt_allowance": self.total_attempt_allowance,
        }

    def to_dict(self) -> dict[str, Any]:
        return {**self._payload(), "checkpoint_digest": self.checkpoint_digest}

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> "EvolutionarySearchCheckpoint":
        if not isinstance(value, Mapping):
            raise ProposerContractError("checkpoint must be a mapping")
        required = {
            "schema_version", "proposer_id", "problem_id", "problem_digest",
            "configuration_digest", "seed", "rng_algorithm", "rng_state", "seen_expressions",
            "population", "pending_expression", "total_evaluations",
            "total_work_units", "total_attempts", "total_attempt_allowance",
            "checkpoint_digest",
        }
        if set(value) != required:
            raise ProposerContractError("checkpoint fields do not match the schema")
        if (
            isinstance(value.get("schema_version"), bool)
            or value.get("schema_version") != EVOLUTIONARY_CHECKPOINT_SCHEMA_VERSION
        ):
            raise ProposerContractError("unsupported evolutionary checkpoint schema")
        for field in ("proposer_id", "problem_id"):
            if not isinstance(value.get(field), str) or not value[field].strip():
                raise ProposerContractError(f"checkpoint {field} must be a non-empty string")
        for field in ("problem_digest", "configuration_digest", "checkpoint_digest"):
            item = value.get(field)
            if not isinstance(item, str) or len(item) != 64 or any(
                char not in "0123456789abcdef" for char in item
            ):
                raise ProposerContractError(f"checkpoint {field} must be a SHA-256 digest")
        counters = (
            "seed", "total_evaluations", "total_work_units",
            "total_attempts", "total_attempt_allowance",
        )
        for field in counters:
            item = value.get(field)
            if isinstance(item, bool) or not isinstance(item, int):
                raise ProposerContractError(f"checkpoint {field} must be an integer")
        if any(value[field] < 0 for field in (
            "total_evaluations", "total_work_units", "total_attempts",
            "total_attempt_allowance",
        )):
            raise ProposerContractError("checkpoint counters cannot be negative")
        if value.get("rng_algorithm") != EVOLUTIONARY_RNG_ID:
            raise ProposerContractError("unsupported evolutionary checkpoint RNG algorithm")
        rng_state = _tuple_tree(value["rng_state"])
        if not isinstance(rng_state, tuple):
            raise ProposerContractError("checkpoint RNG state is malformed")
        seen_raw = value.get("seen_expressions")
        population_raw = value.get("population")
        if not isinstance(seen_raw, list) or not isinstance(population_raw, list):
            raise ProposerContractError("checkpoint search collections must be lists")
        seen = tuple(_tuple_tree(item) for item in seen_raw)
        population: list[tuple[float, Expression]] = []
        for item in population_raw:
            if not isinstance(item, Mapping) or set(item) != {"training_mse", "expression"}:
                raise ProposerContractError("checkpoint population entry is malformed")
            score = item["training_mse"]
            if not _finite_real(score) or float(score) < 0.0:
                raise ProposerContractError("checkpoint population score must be finite and non-negative")
            population.append((float(score), _tuple_tree(item["expression"])))
        pending_raw = value.get("pending_expression")
        pending = None if pending_raw is None else _tuple_tree(pending_raw)
        checkpoint = cls(
            proposer_id=value["proposer_id"],
            problem_id=value["problem_id"],
            problem_digest=value["problem_digest"],
            configuration_digest=value["configuration_digest"],
            seed=value["seed"],
            rng_algorithm=value["rng_algorithm"],
            rng_state=rng_state,
            seen_expressions=seen,
            population=tuple(population),
            pending_expression=pending,
            total_evaluations=value["total_evaluations"],
            total_work_units=value["total_work_units"],
            total_attempts=value["total_attempts"],
            total_attempt_allowance=value["total_attempt_allowance"],
            checkpoint_digest=value["checkpoint_digest"],
        )
        payload_digest = hashlib.sha256(
            _canonical_json(checkpoint._payload()).encode("utf-8")
        ).hexdigest()
        if payload_digest != checkpoint.checkpoint_digest:
            raise ProposerContractError("evolutionary checkpoint digest mismatch")
        if checkpoint.total_evaluations != len(checkpoint.seen_expressions):
            raise ProposerContractError("checkpoint evaluation count does not match its seen set")
        if checkpoint.total_attempts < checkpoint.total_evaluations:
            raise ProposerContractError("checkpoint attempt count is smaller than its evaluation count")
        if checkpoint.total_attempt_allowance < checkpoint.total_attempts:
            raise ProposerContractError("checkpoint exceeded its cumulative attempt allowance")
        try:
            rng = random.Random()
            rng.setstate(checkpoint.rng_state)
        except (TypeError, ValueError) as exc:
            raise ProposerContractError("checkpoint RNG state is invalid") from exc
        return checkpoint


@dataclass(frozen=True)
class EvolutionaryProposalStep:
    """One bounded evolutionary tranche and the state required to resume it."""

    batch: ProposalBatch
    checkpoint: EvolutionarySearchCheckpoint


def _new_evolutionary_checkpoint(
    *,
    proposer_id: str,
    problem: DiscoveryProblem,
    problem_digest: str,
    configuration_digest: str,
    seed: int,
    rng_algorithm: str,
    rng_state: tuple[Any, ...],
    seen: Mapping[str, Expression],
    population: Sequence[tuple[float, Expression]],
    pending_expression: Expression | None,
    total_evaluations: int,
    total_work_units: int,
    total_attempts: int,
    total_attempt_allowance: int,
) -> EvolutionarySearchCheckpoint:
    provisional = EvolutionarySearchCheckpoint(
        proposer_id=proposer_id,
        problem_id=problem.problem_id,
        problem_digest=problem_digest,
        configuration_digest=configuration_digest,
        seed=seed,
        rng_algorithm=rng_algorithm,
        rng_state=rng_state,
        seen_expressions=tuple(seen[key] for key in sorted(seen)),
        population=tuple(population),
        pending_expression=pending_expression,
        total_evaluations=total_evaluations,
        total_work_units=total_work_units,
        total_attempts=total_attempts,
        total_attempt_allowance=total_attempt_allowance,
        checkpoint_digest="",
    )
    digest = hashlib.sha256(
        _canonical_json(provisional._payload()).encode("utf-8")
    ).hexdigest()
    return replace(provisional, checkpoint_digest=digest)


class EvolutionaryProgramProposer:
    """Population-based program search using tournament selection and tree variation."""

    proposer_id = "program-evolutionary-v1"

    def __init__(
        self,
        *,
        max_nodes: int = 5,
        population_size: int = 16,
        constants: Sequence[int] = DEFAULT_CONSTANTS,
        operators: Sequence[str] = DEFAULT_OPERATORS,
    ) -> None:
        if isinstance(max_nodes, bool) or not isinstance(max_nodes, int) or max_nodes < 1 or max_nodes > 15 or max_nodes % 2 == 0:
            raise ProposerContractError("max_nodes must be an odd integer between 1 and 15")
        if isinstance(population_size, bool) or not isinstance(population_size, int) or population_size < 2:
            raise ProposerContractError("population_size must be an integer of at least two")
        self.max_nodes = max_nodes
        self.population_size = population_size
        self.constants = _validate_constants(constants)
        self.operators = _validate_operators(operators)

    def _configuration_digest(self) -> str:
        payload = {
            "proposer_id": self.proposer_id,
            "max_nodes": self.max_nodes,
            "population_size": self.population_size,
            "constants": list(self.constants),
            "operators": list(self.operators),
        }
        return hashlib.sha256(_canonical_json(payload).encode("utf-8")).hexdigest()

    def _validate_checkpoint(
        self,
        problem: DiscoveryProblem,
        checkpoint: EvolutionarySearchCheckpoint,
        *,
        seed: int,
    ) -> None:
        if checkpoint.proposer_id != self.proposer_id:
            raise ProposerContractError("checkpoint belongs to a different proposer")
        if checkpoint.problem_id != problem.problem_id:
            raise ProposerContractError("checkpoint belongs to a different problem ID")
        if checkpoint.problem_digest != _problem_checkpoint_digest(problem):
            raise ProposerContractError("checkpoint training problem does not match")
        if checkpoint.configuration_digest != self._configuration_digest():
            raise ProposerContractError("checkpoint proposer configuration does not match")
        if checkpoint.seed != seed:
            raise ProposerContractError("checkpoint seed does not match")
        rng = random.Random()
        try:
            rng.setstate(checkpoint.rng_state)
        except (TypeError, ValueError) as exc:
            raise ProposerContractError("checkpoint RNG state is invalid") from exc

        seen: dict[str, Expression] = {}
        seen_order = [expression_text(expression) for expression in checkpoint.seen_expressions]
        if seen_order != sorted(seen_order):
            raise ProposerContractError("checkpoint seen-expression set is not canonically ordered")
        for expression in checkpoint.seen_expressions:
            self._validate_checkpoint_expression(expression, problem)
            key = expression_text(expression)
            if key in seen:
                raise ProposerContractError("checkpoint contains duplicate evaluated expressions")
            seen[key] = expression
        expected_work = sum(
            _candidate_work_units(expression, problem)
            for expression in checkpoint.seen_expressions
        )
        if expected_work != checkpoint.total_work_units:
            raise ProposerContractError("checkpoint work total does not match evaluated expressions")

        population_keys: list[str] = []
        expected_population: list[tuple[float, Expression]] = []
        for score, expression in checkpoint.population:
            self._validate_checkpoint_expression(expression, problem)
            key = expression_text(expression)
            if key not in seen:
                raise ProposerContractError("checkpoint population contains an unevaluated expression")
            if key in population_keys:
                raise ProposerContractError("checkpoint population contains duplicate expressions")
            actual_score = _training_mse(problem, expression)
            if actual_score is None or not math.isclose(
                score, actual_score, rel_tol=1e-12, abs_tol=1e-15
            ):
                raise ProposerContractError("checkpoint population fitness does not match training data")
            population_keys.append(key)
            expected_population.append((score, expression))
        if len(expected_population) > self.population_size:
            raise ProposerContractError("checkpoint population exceeds the configured size")
        if expected_population != sorted(
            expected_population,
            key=lambda item: (item[0], expression_text(item[1])),
        ):
            raise ProposerContractError("checkpoint population is not in canonical fitness order")
        if checkpoint.pending_expression is not None:
            self._validate_checkpoint_expression(checkpoint.pending_expression, problem)
            if expression_text(checkpoint.pending_expression) in seen:
                raise ProposerContractError("checkpoint pending expression was already evaluated")

    def _validate_checkpoint_expression(
        self, expression: Expression, problem: DiscoveryProblem
    ) -> None:
        if not isinstance(expression, tuple) or not expression:
            raise ProposerContractError("checkpoint expression must be a non-empty tuple")
        kind = expression[0]
        if kind == "var":
            valid = (
                len(expression) == 2
                and isinstance(expression[1], str)
                and expression[1] in problem.variable_names
            )
        elif kind == "const":
            valid = (
                len(expression) == 2
                and isinstance(expression[1], int)
                and not isinstance(expression[1], bool)
                and expression[1] in self.constants
            )
        elif kind in self.operators:
            valid = (
                len(expression) == 3
                and self._is_checkpoint_subexpression(expression[1], problem)
                and self._is_checkpoint_subexpression(expression[2], problem)
            )
        else:
            valid = False
        if not valid or expression_complexity(expression) > self.max_nodes:
            raise ProposerContractError("checkpoint contains an expression outside its grammar")

    def _is_checkpoint_subexpression(
        self, expression: Any, problem: DiscoveryProblem
    ) -> bool:
        if not isinstance(expression, tuple) or not expression:
            return False
        kind = expression[0]
        if kind == "var":
            return (
                len(expression) == 2
                and isinstance(expression[1], str)
                and expression[1] in problem.variable_names
            )
        if kind == "const":
            return (
                len(expression) == 2
                and isinstance(expression[1], int)
                and not isinstance(expression[1], bool)
                and expression[1] in self.constants
            )
        return (
            isinstance(kind, str)
            and kind in self.operators
            and len(expression) == 3
            and self._is_checkpoint_subexpression(expression[1], problem)
            and self._is_checkpoint_subexpression(expression[2], problem)
        )

    def propose(
        self, problem: DiscoveryProblem, *, budget: int, seed: int,
        work_budget: int | None = None,
    ) -> ProposalBatch:
        """Run one independent search, preserving the original proposer API."""
        return self.propose_resumable(
            problem, budget=budget, seed=seed, work_budget=work_budget
        ).batch

    def propose_resumable(
        self,
        problem: DiscoveryProblem,
        *,
        budget: int,
        seed: int,
        work_budget: int | None,
        checkpoint: EvolutionarySearchCheckpoint | Mapping[str, Any] | None = None,
    ) -> EvolutionaryProposalStep:
        """Run one tranche and return a digest-checked checkpoint for exact continuation.

        The static-work budget is additive across calls. A candidate generated
        at the end of one tranche but too expensive for that tranche is retained
        as pending and evaluated first on the next call. Random state, seen
        expressions, and the evolutionary population are all resumed.
        """
        budget, seed, work_budget = _validated_budget(budget, seed, work_budget)
        if checkpoint is None:
            rng = random.Random(seed)
            seen: dict[str, Expression] = {}
            population: list[tuple[float, Expression]] = []
            pending_expression: Expression | None = None
            total_evaluations = 0
            total_work_units = 0
            total_attempts = 0
            total_attempt_allowance = 0
        else:
            restored = EvolutionarySearchCheckpoint.from_dict(
                checkpoint.to_dict()
                if isinstance(checkpoint, EvolutionarySearchCheckpoint)
                else checkpoint
            )
            self._validate_checkpoint(problem, restored, seed=seed)
            rng = random.Random()
            rng.setstate(restored.rng_state)
            seen = {
                expression_text(expression): expression
                for expression in restored.seen_expressions
            }
            population = list(restored.population)
            pending_expression = restored.pending_expression
            total_evaluations = restored.total_evaluations
            total_work_units = restored.total_work_units
            total_attempts = restored.total_attempts
            total_attempt_allowance = restored.total_attempt_allowance

        problem_digest = _problem_checkpoint_digest(problem)
        configuration_digest = self._configuration_digest()
        leaves = _leaf_nodes(problem, self.constants)
        candidates: list[ExpressionCandidate] = []
        evaluations = 0
        work_used = 0
        work_budget_exhausted = False
        attempt_limit = budget * 60
        total_attempt_allowance += attempt_limit
        local_attempts = 0

        while evaluations < budget and (
            pending_expression is not None or total_attempts < total_attempt_allowance
        ):
            if pending_expression is not None:
                expression = pending_expression
                pending_expression = None
            else:
                local_attempts += 1
                total_attempts += 1
                if len(population) < 3 or rng.random() < 0.20:
                    expression = _random_bounded_tree(
                        rng, leaves, self.operators, max_nodes=self.max_nodes
                    )
                else:
                    tournament_size = min(4, len(population))
                    first = min(
                        rng.sample(population, tournament_size),
                        key=lambda item: item[0],
                    )[1]
                    if rng.random() < 0.30:
                        second = min(
                            rng.sample(population, tournament_size),
                            key=lambda item: item[0],
                        )[1]
                        expression = _crossover_tree(
                            first, second, rng, leaves, self.operators,
                            max_nodes=self.max_nodes,
                        )
                    else:
                        expression = _mutate_tree(
                            first, rng, leaves, self.operators,
                            max_nodes=self.max_nodes,
                        )

            key = expression_text(expression)
            if key in seen:
                continue
            cost = _candidate_work_units(expression, problem)
            if work_budget is not None and work_used + cost > work_budget:
                pending_expression = expression
                work_budget_exhausted = True
                break

            seen[key] = expression
            evaluations += 1
            total_evaluations += 1
            work_used += cost
            total_work_units += cost
            item = _candidate(
                problem, self.proposer_id, expression,
                evaluation_index=evaluations, seed=seed,
                metadata={
                    "search": "tournament-mutation-crossover-resumable",
                    "max_nodes": self.max_nodes,
                    "population_size": self.population_size,
                    "cumulative_evaluations": total_evaluations,
                },
            )
            if item is None:
                continue
            candidates.append(item)
            population.append((item.training_mse, expression))
            population.sort(key=lambda pair: (pair[0], expression_text(pair[1])))
            if len(population) > self.population_size:
                population = population[:self.population_size]

        attempt_limit_reached = (
            evaluations < budget
            and not work_budget_exhausted
            and pending_expression is None
            and total_attempts >= total_attempt_allowance
        )
        batch = _batch(
            problem, self.proposer_id, seed, budget, evaluations, candidates,
            work_budget=work_budget,
            work_used=work_used,
            work_budget_exhausted=work_budget_exhausted,
            attempt_limit_reached=attempt_limit_reached,
        )
        next_checkpoint = _new_evolutionary_checkpoint(
            proposer_id=self.proposer_id,
            problem=problem,
            problem_digest=problem_digest,
            configuration_digest=configuration_digest,
            seed=seed,
            rng_algorithm=EVOLUTIONARY_RNG_ID,
            rng_state=rng.getstate(),
            seen=seen,
            population=population,
            pending_expression=pending_expression,
            total_evaluations=total_evaluations,
            total_work_units=total_work_units,
            total_attempts=total_attempts,
            total_attempt_allowance=total_attempt_allowance,
        )
        return EvolutionaryProposalStep(batch=batch, checkpoint=next_checkpoint)
