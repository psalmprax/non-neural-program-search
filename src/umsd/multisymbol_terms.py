"""Bounded typed term grammar for UMSD-GEN-HIDDEN-001.

The grammar enumerates one-sorted syntax trees over declared finite-algebra
function symbols and constants. It is a representation/search primitive only:
it does not propose axioms, select packages, or prove identities.
"""
from __future__ import annotations

import itertools
import re
from dataclasses import dataclass
from typing import Any

from .multisymbol_observations import (
    MultiSymbolObservationError,
    apply_symbol,
    validate_observation_artifact,
)

Term = tuple[Any, ...]
_IDENTIFIER = re.compile(r"[A-Za-z][A-Za-z0-9_.:-]{0,127}")
MAX_VARIABLES = 3
MAX_TERM_DEPTH = 2
MAX_TERMS_LIMIT = 100_000
MAX_COMBINATIONS_LIMIT = 5_000_000


class MultiSymbolTermError(ValueError):
    """Raised when a term is ill-typed or the bounded grammar is invalid."""


class MultiSymbolTermBudgetExceeded(MultiSymbolTermError):
    """Raised when term enumeration reaches a declared resource ceiling."""


@dataclass(frozen=True)
class TermEnumeration:
    """Complete deterministic term enumeration and its finite resource record."""

    terms: tuple[Term, ...]
    variable_names: tuple[str, ...]
    max_depth: int
    depth_counts: tuple[tuple[int, int], ...]
    combinations_examined: int


def _fail(path: str, message: str) -> None:
    raise MultiSymbolTermError(f"{path}: {message}")


def _require_int(value: Any, path: str, minimum: int, maximum: int | None = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        _fail(path, "must be an integer (booleans are not accepted as integers)")
    if value < minimum or (maximum is not None and value > maximum):
        upper = f" and <= {maximum}" if maximum is not None else ""
        _fail(path, f"must be >= {minimum}{upper}")
    return value


def _normalize_variables(variables: tuple[str, ...] | list[str], *, allow_empty: bool) -> tuple[str, ...]:
    if not isinstance(variables, (tuple, list)):
        _fail("variables", "must be a tuple or list of variable identifiers")
    minimum = 0 if allow_empty else 1
    if not minimum <= len(variables) <= MAX_VARIABLES:
        _fail("variables", f"must contain between {minimum} and {MAX_VARIABLES} identifiers")
    normalized: list[str] = []
    for index, name in enumerate(variables):
        if not isinstance(name, str) or not _IDENTIFIER.fullmatch(name):
            _fail(f"variables[{index}]", "must be a non-empty ASCII identifier")
        if name in normalized:
            _fail(f"variables[{index}]", f"duplicate variable identifier {name!r}")
        normalized.append(name)
    return tuple(normalized)


def _symbol_index(artifact: dict[str, Any]) -> dict[str, dict[str, Any]]:
    try:
        normalized = validate_observation_artifact(artifact)
    except MultiSymbolObservationError as exc:
        raise MultiSymbolTermError(f"artifact validation failed: {exc}") from exc
    return {symbol["id"]: symbol for symbol in normalized["signature"]["symbols"]}


def validate_term(
    term: Any,
    artifact: dict[str, Any],
    *,
    variables: tuple[str, ...] | list[str] = ("x", "y", "z"),
) -> Term:
    """Validate a recursive term against the declared one-sorted signature."""
    variable_set = set(_normalize_variables(variables, allow_empty=True))
    symbols = _symbol_index(artifact)

    def visit(node: Any, path: str) -> Term:
        if not isinstance(node, tuple) or not node:
            _fail(path, "term node must be a non-empty tuple")
        tag = node[0]
        if tag == "variable":
            if len(node) != 2 or not isinstance(node[1], str):
                _fail(path, "variable term must be ('variable', name)")
            if node[1] not in variable_set:
                _fail(path, f"unbound variable {node[1]!r}")
            return ("variable", node[1])
        if tag == "constant":
            if len(node) != 2 or not isinstance(node[1], str):
                _fail(path, "constant term must be ('constant', symbol_id)")
            symbol = symbols.get(node[1])
            if symbol is None or symbol["kind"] != "constant":
                _fail(path, f"{node[1]!r} is not a declared constant")
            return ("constant", node[1])
        if tag == "apply":
            if len(node) != 3 or not isinstance(node[1], str) or not isinstance(node[2], tuple):
                _fail(path, "application term must be ('apply', symbol_id, argument_tuple)")
            symbol = symbols.get(node[1])
            if symbol is None or symbol["kind"] != "function":
                _fail(path, f"{node[1]!r} is not a declared function")
            if len(node[2]) != symbol["arity"]:
                _fail(path, f"function {node[1]!r} expects {symbol['arity']} arguments, got {len(node[2])}")
            return (
                "apply", node[1],
                tuple(visit(argument, f"{path}.arguments[{i}]") for i, argument in enumerate(node[2])),
            )
        _fail(path, f"unknown term constructor {tag!r}")
        raise AssertionError("unreachable")

    return visit(term, "term")


def _term_key_unchecked(term: Term) -> str:
    if term[0] == "variable":
        return f"v:{term[1]}"
    if term[0] == "constant":
        return f"c:{term[1]}"
    return f"f:{term[1]}(" + ",".join(_term_key_unchecked(argument) for argument in term[2]) + ")"


def term_key(
    term: Term,
    artifact: dict[str, Any],
    *,
    variables: tuple[str, ...] | list[str] = ("x", "y", "z"),
) -> str:
    """Return a stable structural key after validating the term's types."""
    return _term_key_unchecked(validate_term(term, artifact, variables=variables))


def _term_depth_unchecked(term: Term) -> int:
    if term[0] in {"variable", "constant"}:
        return 0
    return 1 + max(_term_depth_unchecked(argument) for argument in term[2])


def term_depth(
    term: Term,
    artifact: dict[str, Any],
    *,
    variables: tuple[str, ...] | list[str] = ("x", "y", "z"),
) -> int:
    """Return maximum function nesting depth after checking the term."""
    return _term_depth_unchecked(validate_term(term, artifact, variables=variables))


def enumerate_terms(
    training_artifact: dict[str, Any],
    *,
    variables: tuple[str, ...] | list[str] = ("x", "y", "z"),
    max_depth: int = 2,
    max_terms: int = 10_000,
    max_combinations: int = 1_000_000,
) -> TermEnumeration:
    """Enumerate all syntax trees up to a bounded depth over a training signature.

    The function refuses evaluation artifacts. At depth d, applications are
    formed from terms of depth at most d-1, with at least one child at depth
    exactly d-1, so shallower syntax trees are never repeated.
    """
    try:
        artifact = validate_observation_artifact(training_artifact, expected_partition="training")
    except MultiSymbolObservationError as exc:
        raise MultiSymbolTermError(f"term enumeration requires a valid training artifact: {exc}") from exc

    variable_names = _normalize_variables(variables, allow_empty=False)
    depth_limit = _require_int(max_depth, "max_depth", 0, MAX_TERM_DEPTH)
    term_limit = _require_int(max_terms, "max_terms", 1, MAX_TERMS_LIMIT)
    combination_limit = _require_int(max_combinations, "max_combinations", 1, MAX_COMBINATIONS_LIMIT)

    symbols = artifact["signature"]["symbols"]
    functions = [symbol for symbol in symbols if symbol["kind"] == "function"]
    constants = [symbol for symbol in symbols if symbol["kind"] == "constant"]
    leaves: list[Term] = [("variable", name) for name in variable_names]
    leaves.extend(("constant", symbol["id"]) for symbol in constants)
    if len(leaves) > term_limit:
        raise MultiSymbolTermBudgetExceeded("max_terms budget exhausted by variable/constant leaves")

    all_terms: list[Term] = list(leaves)
    terms_at_depth: list[list[Term]] = [list(leaves)]
    combinations_examined = 0

    for depth in range(1, depth_limit + 1):
        next_level: list[Term] = []
        available = tuple(all_terms)
        for function in functions:
            for arguments in itertools.product(available, repeat=function["arity"]):
                if combinations_examined >= combination_limit:
                    raise MultiSymbolTermBudgetExceeded("max_combinations budget exhausted")
                combinations_examined += 1
                if max(_term_depth_unchecked(arg) for arg in arguments) != depth - 1:
                    continue
                if len(all_terms) + len(next_level) >= term_limit:
                    raise MultiSymbolTermBudgetExceeded("max_terms budget exhausted")
                next_level.append(("apply", function["id"], tuple(arguments)))
        next_level.sort(key=_term_key_unchecked)
        all_terms.extend(next_level)
        terms_at_depth.append(next_level)

    return TermEnumeration(
        terms=tuple(all_terms),
        variable_names=variable_names,
        max_depth=depth_limit,
        depth_counts=tuple((d, len(items)) for d, items in enumerate(terms_at_depth)),
        combinations_examined=combinations_examined,
    )


def term_to_json(
    term: Term,
    artifact: dict[str, Any],
    *,
    variables: tuple[str, ...] | list[str] = ("x", "y", "z"),
) -> dict[str, Any]:
    """Serialize a validated term using the UMSD-GEN first-order term grammar."""
    checked = validate_term(term, artifact, variables=variables)
    if checked[0] == "variable":
        return {"variable": checked[1]}
    if checked[0] == "constant":
        return {"constant": checked[1]}
    return {
        "apply": {
            "symbol": checked[1],
            "arguments": [term_to_json(arg, artifact, variables=variables) for arg in checked[2]],
        }
    }


def evaluate_term(
    artifact: dict[str, Any],
    example: dict[str, Any],
    term: Term,
    environment: dict[str, int],
) -> int:
    """Evaluate one typed term on one example belonging to the supplied artifact."""
    if not isinstance(environment, dict):
        _fail("environment", "must map variable identifiers to carrier elements")
    checked = validate_term(term, artifact, variables=tuple(environment.keys()))
    size = _require_int(example.get("carrier_size"), "example.carrier_size", 1, 12)

    def visit(node: Term) -> int:
        if node[0] == "variable":
            name = node[1]
            if name not in environment:
                _fail("environment", f"missing value for variable {name!r}")
            return _require_int(environment[name], f"environment.{name}", 0, size - 1)
        if node[0] == "constant":
            return apply_symbol(artifact, example, node[1], ())
        values = tuple(visit(arg) for arg in node[2])
        return apply_symbol(artifact, example, node[1], values)

    return visit(checked)
