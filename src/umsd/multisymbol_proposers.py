"""Bounded multi-symbol identity proposers for UMSD-GEN-HIDDEN-001.

The direct pair checker and term-function fingerprint grouper are distinct
proposal paths over the same frozen training artifact and typed term grammar.
Every returned identity is a finite-sample conjecture, never a theorem.
This module deliberately accepts a training artifact only; evaluation loading
and scoring live in the separate referee entry point below.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import re
from pathlib import Path
from typing import Any

from .multisymbol_observations import (
    MultiSymbolObservationError,
    assert_compatible_signatures,
    validate_observation_artifact,
)
from .multisymbol_terms import (
    MultiSymbolTermBudgetExceeded,
    MultiSymbolTermError,
    Term,
    enumerate_terms,
    validate_term,
)

PAIRWISE = "MULTISYMBOL_TERM_PAIR_ENUMERATOR"
FINGERPRINT = "MULTISYMBOL_TERM_FUNCTION_FINGERPRINT"
LOOKUP = "FIXED_GROUP_TEMPLATE_LOOKUP"
RESULT_SCHEMA_ID = "UMSD-GEN-MULTISYMBOL-PROPOSER-RESULT"
RESULT_SCHEMA_VERSION = "0.1.0"
DEFAULT_MAX_PAIR_CHECKS = 200_000
DEFAULT_MAX_ASSIGNMENT_CHECKS = 20_000_000
DEFAULT_MAX_TERM_FUNCTION_EVALUATIONS = 5_000_000
DEFAULT_MAX_PROPOSALS = 20_000


class MultiSymbolProposerError(ValueError):
    """Raised for invalid training evidence, proposer configuration or formula data."""


class MultiSymbolProposerBudgetExceeded(MultiSymbolProposerError):
    """Raised for an invalid limit; runtime budget exhaustion is reported in results."""


def _fail(path: str, message: str) -> None:
    raise MultiSymbolProposerError(f"{path}: {message}")


def _require_int(value: Any, path: str, minimum: int, maximum: int | None = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        _fail(path, "must be an integer (booleans are not accepted as integers)")
    if value < minimum or (maximum is not None and value > maximum):
        upper = f" and <= {maximum}" if maximum is not None else ""
        _fail(path, f"must be >= {minimum}{upper}")
    return value


def _validate_training(training_artifact: dict[str, Any]) -> dict[str, Any]:
    try:
        normalized = validate_observation_artifact(
            training_artifact, expected_partition="training"
        )
    except MultiSymbolObservationError as exc:
        raise MultiSymbolProposerError(
            f"proposers accept a validated training artifact only: {exc}"
        ) from exc
    return normalized


def _variable_support(term: Term) -> set[str]:
    if term[0] == "variable":
        return {term[1]}
    if term[0] == "constant":
        return set()
    support: set[str] = set()
    for argument in term[2]:
        support.update(_variable_support(argument))
    return support


def _rename_term(term: Term, mapping: dict[str, str]) -> Term:
    if term[0] == "variable":
        return ("variable", mapping[term[1]])
    if term[0] == "constant":
        return term
    return ("apply", term[1], tuple(_rename_term(arg, mapping) for arg in term[2]))


def _term_key(term: Term) -> str:
    if term[0] == "variable":
        return f"v:{term[1]}"
    if term[0] == "constant":
        return f"c:{term[1]}"
    return f"f:{term[1]}(" + ",".join(_term_key(arg) for arg in term[2]) + ")"


def _canonical_equation(
    left: Term,
    right: Term,
    function_ids: set[str],
    constant_ids: set[str],
) -> tuple[str, dict[str, Any], Term, Term, tuple[str, ...]]:
    """Canonicalize variable names and side orientation without changing semantics."""
    names = tuple(sorted(_variable_support(left) | _variable_support(right)))
    canonical_names = ("x", "y", "z")[:len(names)]
    if len(names) > 3:
        raise MultiSymbolProposerError("formula uses more than three variables")

    best: tuple[str, Term, Term] | None = None
    for permutation in itertools.permutations(canonical_names):
        mapping = dict(zip(names, permutation))
        renamed_left = _rename_term(left, mapping)
        renamed_right = _rename_term(right, mapping)
        left_key, right_key = _term_key(renamed_left), _term_key(renamed_right)
        oriented_left, oriented_right = (
            (renamed_left, renamed_right)
            if left_key <= right_key
            else (renamed_right, renamed_left)
        )
        key = _term_key(oriented_left) + "==" + _term_key(oriented_right)
        if best is None or key < best[0]:
            best = (key, oriented_left, oriented_right)

    if best is None:
        raise MultiSymbolProposerError("equation canonicalization generated no variable mapping")

    key, canonical_left, canonical_right = best

    def to_json(term: Term) -> dict[str, Any]:
        if term[0] == "variable":
            return {"variable": term[1]}
        if term[0] == "constant":
            if term[1] not in constant_ids:
                raise MultiSymbolProposerError("canonical equation references an undeclared constant")
            return {"constant": term[1]}
        if term[1] not in function_ids:
            raise MultiSymbolProposerError("canonical equation references an undeclared function")
        return {
            "apply": {
                "symbol": term[1],
                "arguments": [to_json(argument) for argument in term[2]],
            }
        }

    equality = {"equals": [to_json(canonical_left), to_json(canonical_right)]}
    if canonical_names:
        formula = {
            "forall": {
                "variables": list(canonical_names),
                "body": equality,
            }
        }
    else:
        formula = equality
    return key, formula, canonical_left, canonical_right, canonical_names


def _example_tables(example: dict[str, Any]) -> tuple[int, dict[str, dict[str, Any]]]:
    size = example["carrier_size"]
    return size, {
        item["symbol_id"]: item for item in example["interpretations"]
    }


def _eval_recursive(
    term: Term,
    assignment: dict[str, int],
    size: int,
    tables: dict[str, dict[str, Any]],
) -> int:
    tag = term[0]
    if tag == "variable":
        return assignment[term[1]]
    if tag == "constant":
        return tables[term[1]]["value"]
    arguments = tuple(
        _eval_recursive(argument, assignment, size, tables)
        for argument in term[2]
    )
    index = 0
    for argument in arguments:
        index = index * size + argument
    return tables[term[1]]["values"][index]


def _formula_digest(formula: dict[str, Any]) -> str:
    raw = json.dumps(formula, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def _proposal(
    formula: dict[str, Any],
    proposer: str,
    *,
    term_depth: int,
    term_nodes: int,
    training_checks: int,
) -> dict[str, Any]:
    return {
        "proposal_id": "MSEQ-" + _formula_digest(formula),
        "proposer": proposer,
        "formula": formula,
        "max_term_depth": term_depth,
        "term_node_cost": term_nodes,
        "training_assignment_checks": training_checks,
        "status": "CONJECTURE_SUPPORTED_ON_TRAIN",
    }


def _term_nodes(term: Term) -> int:
    if term[0] in {"variable", "constant"}:
        return 1
    return 1 + sum(_term_nodes(argument) for argument in term[2])


def _direct_pair_holds(
    left: Term,
    right: Term,
    variables: tuple[str, ...],
    examples: list[dict[str, Any]],
    *,
    assignment_budget_remaining: int,
) -> tuple[bool | None, int]:
    checks = 0
    for example in examples:
        size, tables = _example_tables(example)
        for values in itertools.product(range(size), repeat=len(variables)):
            if checks >= assignment_budget_remaining:
                return None, checks
            assignment = dict(zip(variables, values))
            lhs = _eval_recursive(left, assignment, size, tables)
            rhs = _eval_recursive(right, assignment, size, tables)
            checks += 1
            if lhs != rhs:
                return False, checks
    return True, checks


def propose_pairwise(
    training_artifact: dict[str, Any],
    *,
    variables: tuple[str, ...] | list[str] = ("x", "y", "z"),
    max_depth: int = 2,
    max_terms: int = 10_000,
    max_combinations: int = 1_000_000,
    max_pair_checks: int = DEFAULT_MAX_PAIR_CHECKS,
    max_assignment_checks: int = DEFAULT_MAX_ASSIGNMENT_CHECKS,
    max_proposals: int = DEFAULT_MAX_PROPOSALS,
) -> dict[str, Any]:
    """Directly checks each unordered typed term pair on all training assignments."""
    artifact = _validate_training(training_artifact)
    max_pair_checks = _require_int(max_pair_checks, "max_pair_checks", 1)
    max_assignment_checks = _require_int(max_assignment_checks, "max_assignment_checks", 1)
    max_proposals = _require_int(max_proposals, "max_proposals", 1)

    try:
        enumeration = enumerate_terms(
            artifact,
            variables=variables,
            max_depth=max_depth,
            max_terms=max_terms,
            max_combinations=max_combinations,
        )
    except MultiSymbolTermError as exc:
        raise MultiSymbolProposerError(f"term enumeration failed: {exc}") from exc

    examples = artifact["examples"]
    function_ids = {
        item["id"] for item in artifact["signature"]["symbols"]
        if item["kind"] == "function"
    }
    constant_ids = {
        item["id"] for item in artifact["signature"]["symbols"]
        if item["kind"] == "constant"
    }

    proposals: dict[str, dict[str, Any]] = {}
    seen: set[str] = set()
    pair_checks = assignment_checks = 0
    complete = True
    stop_reason = "term-pair grammar exhausted"

    for left_index, left in enumerate(enumeration.terms):
        for right in enumeration.terms[left_index + 1:]:
            key, formula, canonical_left, canonical_right, binders = _canonical_equation(
                left, right, function_ids, constant_ids
            )
            if key in seen:
                continue
            if pair_checks >= max_pair_checks:
                complete, stop_reason = False, "max_pair_checks exhausted"
                break
            seen.add(key)
            pair_checks += 1
            outcome, checks = _direct_pair_holds(
                canonical_left,
                canonical_right,
                binders,
                examples,
                assignment_budget_remaining=max_assignment_checks - assignment_checks,
            )
            assignment_checks += checks
            if outcome is None:
                complete, stop_reason = False, "max_assignment_checks exhausted"
                break
            if outcome:
                proposals[key] = _proposal(
                    formula,
                    PAIRWISE,
                    term_depth=max(
                        _term_depth_local(canonical_left),
                        _term_depth_local(canonical_right),
                    ),
                    term_nodes=_term_nodes(canonical_left) + _term_nodes(canonical_right),
                    training_checks=checks,
                )
                if len(proposals) >= max_proposals:
                    complete, stop_reason = False, "max_proposals reached"
                    break
        if not complete:
            break

    ordered = sorted(
        proposals.values(),
        key=lambda item: (
            item["max_term_depth"],
            item["term_node_cost"],
            item["proposal_id"],
        ),
    )
    return {
        "proposer": PAIRWISE,
        "complete": complete,
        "stop_reason": stop_reason,
        "terms_generated": len(enumeration.terms),
        "depth_counts": [list(item) for item in enumeration.depth_counts],
        "combinations_examined": enumeration.combinations_examined,
        "pair_checks": pair_checks,
        "assignment_checks": assignment_checks,
        "proposals": ordered,
    }


def _term_depth_local(term: Term) -> int:
    if term[0] in {"variable", "constant"}:
        return 0
    return 1 + max(_term_depth_local(argument) for argument in term[2])


def _compile_postfix(term: Term, variable_index: dict[str, int]) -> list[tuple[str, Any]]:
    program: list[tuple[str, Any]] = []
    stack: list[tuple[str, Any]] = [("visit", term)]
    while stack:
        action, node = stack.pop()
        if action == "emit":
            program.append(node)
        elif node[0] == "variable":
            program.append(("variable", variable_index[node[1]]))
        elif node[0] == "constant":
            program.append(("constant", node[1]))
        else:
            stack.append(("emit", ("apply", (node[1], len(node[2])))))
            for argument in reversed(node[2]):
                stack.append(("visit", argument))
    return program


def _eval_postfix(
    program: list[tuple[str, Any]],
    values: tuple[int, ...],
    size: int,
    tables: dict[str, dict[str, Any]],
) -> int:
    stack: list[int] = []
    for opcode, operand in program:
        if opcode == "variable":
            stack.append(values[operand])
        elif opcode == "constant":
            stack.append(tables[operand]["value"])
        elif opcode == "apply":
            symbol_id, arity = operand
            args = stack[-arity:]
            del stack[-arity:]
            index = 0
            for value in args:
                index = index * size + value
            stack.append(tables[symbol_id]["values"][index])
        else:
            raise MultiSymbolProposerError(f"unknown postfix opcode {opcode!r}")
    if len(stack) != 1:
        raise MultiSymbolProposerError("compiled term program left an invalid evaluation stack")
    return stack[0]


def propose_fingerprints(
    training_artifact: dict[str, Any],
    *,
    variables: tuple[str, ...] | list[str] = ("x", "y", "z"),
    max_depth: int = 2,
    max_terms: int = 10_000,
    max_combinations: int = 1_000_000,
    max_pair_checks: int = DEFAULT_MAX_PAIR_CHECKS,
    max_term_function_evaluations: int = DEFAULT_MAX_TERM_FUNCTION_EVALUATIONS,
    max_proposals: int = DEFAULT_MAX_PROPOSALS,
) -> dict[str, Any]:
    """Groups terms by complete multi-example function vectors, then proposes equalities."""
    artifact = _validate_training(training_artifact)
    max_pair_checks = _require_int(max_pair_checks, "max_pair_checks", 1)
    max_term_function_evaluations = _require_int(
        max_term_function_evaluations, "max_term_function_evaluations", 1
    )
    max_proposals = _require_int(max_proposals, "max_proposals", 1)

    try:
        enumeration = enumerate_terms(
            artifact,
            variables=variables,
            max_depth=max_depth,
            max_terms=max_terms,
            max_combinations=max_combinations,
        )
    except MultiSymbolTermError as exc:
        raise MultiSymbolProposerError(f"term enumeration failed: {exc}") from exc

    variable_names = enumeration.variable_names
    variable_index = {name: index for index, name in enumerate(variable_names)}
    examples = artifact["examples"]
    required_evaluations = len(enumeration.terms) * sum(
        item["carrier_size"] ** len(variable_names) for item in examples
    )
    if required_evaluations > max_term_function_evaluations:
        return {
            "proposer": FINGERPRINT,
            "complete": False,
            "stop_reason": "max_term_function_evaluations exhausted",
            "terms_generated": len(enumeration.terms),
            "depth_counts": [list(item) for item in enumeration.depth_counts],
            "combinations_examined": enumeration.combinations_examined,
            "term_function_evaluations": 0,
            "pair_checks": 0,
            "proposals": [],
        }

    programs = {
        _term_key(term): _compile_postfix(term, variable_index)
        for term in enumeration.terms
    }
    vectors: dict[str, list[tuple[int, ...]]] = {
        _term_key(term): [] for term in enumeration.terms
    }
    term_function_evaluations = 0
    for example in examples:
        size, tables = _example_tables(example)
        assignments = tuple(itertools.product(range(size), repeat=len(variable_names)))
        for term in enumeration.terms:
            program = programs[_term_key(term)]
            vector = tuple(
                _eval_postfix(program, values, size, tables)
                for values in assignments
            )
            vectors[_term_key(term)].append(vector)
            term_function_evaluations += len(assignments)

    groups: dict[tuple[tuple[int, ...], ...], list[Term]] = {}
    for term in enumeration.terms:
        fingerprint = tuple(vectors[_term_key(term)])
        groups.setdefault(fingerprint, []).append(term)

    function_ids = {
        item["id"] for item in artifact["signature"]["symbols"]
        if item["kind"] == "function"
    }
    constant_ids = {
        item["id"] for item in artifact["signature"]["symbols"]
        if item["kind"] == "constant"
    }
    proposals: dict[str, dict[str, Any]] = {}
    pair_checks = 0
    complete = True
    stop_reason = "term-function partition exhausted"

    for equivalent_terms in groups.values():
        equivalent_terms.sort(key=lambda term: _term_key(term))
        for left_index, left in enumerate(equivalent_terms):
            for right in equivalent_terms[left_index + 1:]:
                if pair_checks >= max_pair_checks:
                    complete, stop_reason = False, "max_pair_checks exhausted"
                    break
                pair_checks += 1
                key, formula, canonical_left, canonical_right, _binders = _canonical_equation(
                    left, right, function_ids, constant_ids
                )
                if key not in proposals:
                    proposals[key] = _proposal(
                        formula,
                        FINGERPRINT,
                        term_depth=max(
                            _term_depth_local(canonical_left),
                            _term_depth_local(canonical_right),
                        ),
                        term_nodes=_term_nodes(canonical_left) + _term_nodes(canonical_right),
                        training_checks=0,
                    )
                    if len(proposals) >= max_proposals:
                        complete, stop_reason = False, "max_proposals reached"
                        break
            if not complete:
                break
        if not complete:
            break

    ordered = sorted(
        proposals.values(),
        key=lambda item: (
            item["max_term_depth"],
            item["term_node_cost"],
            item["proposal_id"],
        ),
    )
    return {
        "proposer": FINGERPRINT,
        "complete": complete,
        "stop_reason": stop_reason,
        "terms_generated": len(enumeration.terms),
        "depth_counts": [list(item) for item in enumeration.depth_counts],
        "combinations_examined": enumeration.combinations_examined,
        "term_function_evaluations": term_function_evaluations,
        "pair_checks": pair_checks,
        "proposals": ordered,
    }



def fixed_group_template_baseline(
    training_artifact: dict[str, Any],
    *,
    max_assignment_checks: int = DEFAULT_MAX_ASSIGNMENT_CHECKS,
) -> dict[str, Any]:
    """Evaluate the four known group equations as an explicit prior baseline.

    This routine performs no discovery or template search. Its equations are
    supplied by the evaluator as prior knowledge and are always labelled as
    such. It checks them against training observations only.
    """
    artifact = _validate_training(training_artifact)
    max_assignment_checks = _require_int(
        max_assignment_checks, "max_assignment_checks", 1
    )
    symbols = {item["id"]: item for item in artifact["signature"]["symbols"]}
    required = {
        "f0": ("function", 2),
        "f1": ("function", 1),
        "c0": ("constant", 0),
    }
    for symbol_id, expected in required.items():
        found = symbols.get(symbol_id)
        if found is None or (found["kind"], found["arity"]) != expected:
            _fail(
                "training_artifact.signature",
                "fixed group template requires f0:Carrier^2->Carrier, "
                "f1:Carrier->Carrier and c0:Carrier",
            )

    x: Term = ("variable", "x")
    y: Term = ("variable", "y")
    z: Term = ("variable", "z")
    c0: Term = ("constant", "c0")
    f0 = lambda left, right: ("apply", "f0", (left, right))
    f1 = lambda value: ("apply", "f1", (value,))

    templates = (
        (
            "TEMPLATE-AX-ASSOC",
            f0(f0(x, y), z),
            f0(x, f0(y, z)),
        ),
        (
            "TEMPLATE-AX-LEFT-UNIT",
            f0(c0, x),
            x,
        ),
        (
            "TEMPLATE-AX-RIGHT-UNIT",
            f0(x, c0),
            x,
        ),
        (
            "TEMPLATE-AX-LEFT-INVERSE",
            f0(f1(x), x),
            c0,
        ),
    )
    assignment_checks = 0
    complete = True
    proposals: list[dict[str, Any]] = []
    for proposal_id, left, right in templates:
        _key, formula, canonical_left, canonical_right, variables = _canonical_equation(
            left,
            right,
            {"f0", "f1"},
            {"c0"},
        )
        outcome, checks = _direct_pair_holds(
            canonical_left,
            canonical_right,
            variables,
            artifact["examples"],
            assignment_budget_remaining=max_assignment_checks - assignment_checks,
        )
        assignment_checks += checks
        if outcome is True:
            training_status = "SUPPORTED_ON_ALL_TRAINING_EXAMPLES"
        elif outcome is False:
            training_status = "REFUTED_BY_TRAINING_EXAMPLE"
        else:
            training_status = "UNRESOLVED_TEMPLATE_BUDGET"
            complete = False
        proposals.append({
            "proposal_id": proposal_id,
            "proposer": LOOKUP,
            "formula": formula,
            "status": "KNOWN_TEMPLATE_PRIOR_NOT_DISCOVERED",
            "training_status": training_status,
            "training_assignment_checks": checks,
        })
        if outcome is None:
            break

    return {
        "baseline": LOOKUP,
        "baseline_kind": "KNOWN_TEMPLATE_PRIOR",
        "discovery_claim": False,
        "search_performed": False,
        "complete": complete,
        "stop_reason": (
            "all four fixed reference equations checked"
            if complete else "max_assignment_checks exhausted"
        ),
        "training_assignment_checks": assignment_checks,
        "proposals": proposals,
        "assurance_boundary": (
            "The four equations are supplied prior knowledge, not discovered "
            "by the multi-symbol proposers. Training support is finite-table "
            "evidence only and is not a universal proof."
        ),
    }

def _formula_terms(formula: dict[str, Any]) -> tuple[tuple[str, ...], dict[str, Any], dict[str, Any]]:
    if set(formula) == {"forall"}:
        quantified = formula["forall"]
        variables = tuple(quantified["variables"])
        equality = quantified["body"]
    else:
        variables = ()
        equality = formula
    if not isinstance(equality, dict) or set(equality) != {"equals"}:
        raise MultiSymbolProposerError("unsupported identity formula shape")
    left_json, right_json = equality["equals"]
    return variables, left_json, right_json


def _json_term_to_tuple(term: dict[str, Any]) -> Term:
    if "variable" in term:
        return ("variable", term["variable"])
    if "constant" in term:
        return ("constant", term["constant"])
    application = term["apply"]
    return (
        "apply",
        application["symbol"],
        tuple(_json_term_to_tuple(argument) for argument in application["arguments"]),
    )


def evaluate_proposals(
    proposals: list[dict[str, Any]],
    training_artifact: dict[str, Any],
    evaluation_artifact: dict[str, Any],
    *,
    max_assignment_checks: int = DEFAULT_MAX_ASSIGNMENT_CHECKS,
) -> dict[str, Any]:
    """Separate referee: compare artifact signatures, then test proposals on evaluation data."""
    try:
        training = validate_observation_artifact(
            training_artifact, expected_partition="training"
        )
        artifact = validate_observation_artifact(
            evaluation_artifact, expected_partition="evaluation"
        )
        assert_compatible_signatures(training, artifact)
    except MultiSymbolObservationError as exc:
        raise MultiSymbolProposerError(f"referee artifact validation failed: {exc}") from exc

    max_assignment_checks = _require_int(
        max_assignment_checks, "max_assignment_checks", 1
    )
    results: list[dict[str, Any]] = []
    assignment_checks = 0
    for proposal in proposals:
        formula = proposal.get("formula")
        if not isinstance(formula, dict):
            _fail("proposal.formula", "must be an object")
        variables, left_json, right_json = _formula_terms(formula)
        left, right = _json_term_to_tuple(left_json), _json_term_to_tuple(right_json)
        try:
            left = validate_term(left, artifact, variables=variables)
            right = validate_term(right, artifact, variables=variables)
        except MultiSymbolTermError as exc:
            raise MultiSymbolProposerError(f"referee rejected an ill-typed proposal: {exc}") from exc
        refuted = False
        unresolved = False
        counterexample = None
        for example in artifact["examples"]:
            size, tables = _example_tables(example)
            for values in itertools.product(range(size), repeat=len(variables)):
                if assignment_checks >= max_assignment_checks:
                    unresolved = True
                    break
                assignment = dict(zip(variables, values))
                lhs = _eval_recursive(left, assignment, size, tables)
                rhs = _eval_recursive(right, assignment, size, tables)
                assignment_checks += 1
                if lhs != rhs:
                    refuted = True
                    counterexample = {
                        "example_id": example["id"],
                        "assignment": list(values),
                        "left_value": lhs,
                        "right_value": rhs,
                    }
                    break
            if refuted or unresolved:
                break
        status = (
            "REFUTED_BY_EVALUATION_EXAMPLE" if refuted
            else "UNRESOLVED_EVALUATION_BUDGET" if unresolved
            else "SUPPORTED_ON_ALL_EVALUATION_EXAMPLES"
        )
        results.append({
            "proposal_id": proposal.get("proposal_id"),
            "status": status,
            "counterexample": counterexample,
        })
        if unresolved:
            break
    return {
        "results": results,
        "assignment_checks": assignment_checks,
    }


def run_training_proposers(
    training_artifact: dict[str, Any],
    *,
    source_sha256: str,
    variables: tuple[str, ...] | list[str] = ("x", "y", "z"),
    max_depth: int = 2,
    max_terms: int = 10_000,
    max_combinations: int = 1_000_000,
    max_pair_checks: int = DEFAULT_MAX_PAIR_CHECKS,
    max_assignment_checks: int = DEFAULT_MAX_ASSIGNMENT_CHECKS,
    max_term_function_evaluations: int = DEFAULT_MAX_TERM_FUNCTION_EVALUATIONS,
    max_proposals: int = DEFAULT_MAX_PROPOSALS,
) -> dict[str, Any]:
    """Run both bounded proposers on training evidence only."""
    if not isinstance(source_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", source_sha256):
        _fail("source_sha256", "must be a lowercase SHA-256 digest")
    artifact = _validate_training(training_artifact)
    common = {
        "variables": variables,
        "max_depth": max_depth,
        "max_terms": max_terms,
        "max_combinations": max_combinations,
        "max_pair_checks": max_pair_checks,
        "max_proposals": max_proposals,
    }
    pairwise = propose_pairwise(
        artifact,
        max_assignment_checks=max_assignment_checks,
        **common,
    )
    fingerprint = propose_fingerprints(
        artifact,
        max_term_function_evaluations=max_term_function_evaluations,
        **common,
    )
    pairwise_ids = {item["proposal_id"]: item for item in pairwise["proposals"]}
    fingerprint_ids = {item["proposal_id"]: item for item in fingerprint["proposals"]}
    common_ids = sorted(set(pairwise_ids) & set(fingerprint_ids))
    return {
        "schema_id": RESULT_SCHEMA_ID,
        "schema_version": RESULT_SCHEMA_VERSION,
        "corpus_id": artifact["corpus_id"],
        "artifact_id": artifact["artifact_id"],
        "source_sha256": source_sha256,
        "training_example_ids": [item["id"] for item in artifact["examples"]],
        "evaluation_artifact_loaded": False,
        "grammar": {
            "variables": list(variables),
            "max_term_depth": max_depth,
            "max_terms": max_terms,
            "max_combinations": max_combinations,
        },
        "budgets": {
            "max_pair_checks": max_pair_checks,
            "max_assignment_checks": max_assignment_checks,
            "max_term_function_evaluations": max_term_function_evaluations,
            "max_proposals": max_proposals,
        },
        "proposers": [pairwise, fingerprint],
        "algorithmic_agreement": {
            "common_proposal_count": len(common_ids),
            "common_proposal_ids": common_ids,
            "scope": "same finite training examples and typed grammar; distinct search/evaluation paths, not independent review",
        },
        "assurance_boundary": (
            "A proposal is only a universal identity conjecture supported by finite training tables. "
            "No identity is proved, no axiom package is synthesized, and no novelty claim is made. "
            "Evaluation examples are not loaded or consumed by either proposer."
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("training_artifact", type=Path)
    parser.add_argument("--max-depth", type=int, default=2)
    parser.add_argument("--variables", default="x,y,z")
    parser.add_argument("--max-terms", type=int, default=10_000)
    parser.add_argument("--max-combinations", type=int, default=1_000_000)
    parser.add_argument("--max-pair-checks", type=int, default=DEFAULT_MAX_PAIR_CHECKS)
    parser.add_argument("--max-assignment-checks", type=int, default=DEFAULT_MAX_ASSIGNMENT_CHECKS)
    parser.add_argument("--max-term-function-evaluations", type=int, default=DEFAULT_MAX_TERM_FUNCTION_EVALUATIONS)
    parser.add_argument("--max-proposals", type=int, default=DEFAULT_MAX_PROPOSALS)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        from .multisymbol_observations import load_training_input
        artifact, digest = load_training_input(args.training_artifact)
        variables = tuple(name.strip() for name in args.variables.split(",") if name.strip())
        result = run_training_proposers(
            artifact,
            source_sha256=digest,
            variables=variables,
            max_depth=args.max_depth,
            max_terms=args.max_terms,
            max_combinations=args.max_combinations,
            max_pair_checks=args.max_pair_checks,
            max_assignment_checks=args.max_assignment_checks,
            max_term_function_evaluations=args.max_term_function_evaluations,
            max_proposals=args.max_proposals,
        )
    except (MultiSymbolProposerError, MultiSymbolTermError, OSError) as exc:
        parser.error(str(exc))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(
        f"training-only run complete={all(p['complete'] for p in result['proposers'])}; "
        f"proposal counts={[len(p['proposals']) for p in result['proposers']]}; "
        f"evaluation_artifact_loaded={result['evaluation_artifact_loaded']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
