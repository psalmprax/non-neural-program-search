"""Bounded equational-identity proposers for finite one-operation algebras.

Two algorithmically distinct methods are implemented:
- exhaustive pairwise checking of syntactic term pairs;
- grouping terms by their complete finite term-function fingerprints.

They use the same frozen term grammar and training examples. They are distinct
proposal algorithms, not independent scientific reviewers or proof systems.
Every output is a conjectural identity over the observed training examples.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import re
from pathlib import Path
from typing import Any

OBSERVATION_SCHEMA_ID = "UMSD-GEN-OBSERVATIONS"
OBSERVATION_SCHEMA_VERSION = "1.0.0"
PAIRWISE = "TERM_PAIR_ENUMERATOR"
FINGERPRINT = "TERM_FUNCTION_FINGERPRINT"
LOOKUP = "FIXED_ASSOCIATIVITY_TEMPLATE_LOOKUP"
PROPOSER_VERSION = "0.1.0"


class AxiomProposerError(ValueError):
    """Raised for malformed evidence corpora or invalid proposer budgets."""


def _fail(path: str, message: str) -> None:
    raise AxiomProposerError(f"{path}: {message}")


def _require_int(value: Any, path: str, minimum: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        _fail(path, f"must be an integer >= {minimum}")
    return value


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise AxiomProposerError(f"duplicate JSON object key {key!r}")
        result[key] = value
    return result


def _reject_float(value: str) -> None:
    raise AxiomProposerError(f"floating-point JSON number {value!r} is not permitted")


def validate_observation_corpus(document: Any) -> dict[str, Any]:
    """Validate complete operation tables for the one-binary-operation pilot."""
    if not isinstance(document, dict):
        _fail("corpus", "must be an object")
    required = {"schema_id", "schema_version", "corpus_id", "operation", "examples"}
    if set(document) != required:
        _fail("corpus", f"must contain exactly {sorted(required)}")
    if document["schema_id"] != OBSERVATION_SCHEMA_ID:
        _fail("corpus.schema_id", "unsupported observation schema")
    if document["schema_version"] != OBSERVATION_SCHEMA_VERSION:
        _fail("corpus.schema_version", "unsupported observation schema version")
    if not isinstance(document["corpus_id"], str) or not document["corpus_id"].strip():
        _fail("corpus.corpus_id", "must be a non-empty string")

    operation = document["operation"]
    if not isinstance(operation, dict) or set(operation) != {"symbol_id", "arity"}:
        _fail("corpus.operation", "must declare exactly symbol_id and arity")
    symbol_id = operation["symbol_id"]
    if not isinstance(symbol_id, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.:-]*", symbol_id):
        _fail("corpus.operation.symbol_id", "must be a valid operation identifier")
    if type(operation["arity"]) is not int or operation["arity"] != 2:
        _fail("corpus.operation.arity", "v0.1 proposer supports exactly one binary operation")

    examples = document["examples"]
    if not isinstance(examples, list) or not examples:
        _fail("corpus.examples", "must be a non-empty list")
    ids: set[str] = set()
    train_count = heldout_count = 0
    validated: list[dict[str, Any]] = []
    for index, example in enumerate(examples):
        path = f"corpus.examples[{index}]"
        if not isinstance(example, dict) or set(example) != {
            "id", "partition", "carrier_size", "operation_table"
        }:
            _fail(path, "must contain exactly id, partition, carrier_size and operation_table")
        example_id = example["id"]
        if not isinstance(example_id, str) or not example_id.strip() or example_id in ids:
            _fail(f"{path}.id", "must be a unique non-empty string")
        ids.add(example_id)
        partition = example["partition"]
        if not isinstance(partition, str) or partition not in {"train", "heldout"}:
            _fail(f"{path}.partition", "must be train or heldout")
        train_count += partition == "train"
        heldout_count += partition == "heldout"
        size = _require_int(example["carrier_size"], f"{path}.carrier_size", 1)
        if size > 12:
            _fail(f"{path}.carrier_size", "v0.1 observation controls are limited to carrier size <= 12")
        table = example["operation_table"]
        if not isinstance(table, list) or len(table) != size * size:
            _fail(f"{path}.operation_table", f"must contain exactly carrier_size^2 = {size * size} values")
        for cell, value in enumerate(table):
            value = _require_int(value, f"{path}.operation_table[{cell}]", 0)
            if value >= size:
                _fail(f"{path}.operation_table[{cell}]", "result must be a carrier element")
        validated.append({
            "id": example_id,
            "partition": partition,
            "carrier_size": size,
            "operation_table": list(table),
        })
    if train_count < 2:
        _fail("corpus.examples", "at least two training examples are required")
    if heldout_count < 1:
        _fail("corpus.examples", "at least one held-out example is required")
    return {
        "corpus_id": document["corpus_id"],
        "operation_id": symbol_id,
        "examples": validated,
        "training_ids": [e["id"] for e in validated if e["partition"] == "train"],
        "heldout_ids": [e["id"] for e in validated if e["partition"] == "heldout"],
    }


def load_observation_corpus(path: str | Path) -> tuple[dict[str, Any], str]:
    source = Path(path).read_bytes()
    try:
        document = json.loads(
            source.decode("utf-8"),
            object_pairs_hook=_reject_duplicate_keys,
            parse_float=_reject_float,
            parse_constant=lambda value: (_ for _ in ()).throw(
                AxiomProposerError(f"non-standard JSON constant {value!r} is not permitted")
            ),
        )
    except AxiomProposerError:
        raise
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise AxiomProposerError(f"cannot parse observation corpus: {exc}") from exc
    return validate_observation_corpus(document), hashlib.sha256(source).hexdigest()


def _variables(count: int) -> tuple[str, ...]:
    return ("x", "y", "z")[:count]


def _term_key(term: tuple[Any, ...]) -> str:
    if term[0] == "v":
        return f"v:{term[1]}"
    return f"o({_term_key(term[1])},{_term_key(term[2])})"


def _term_depth(term: tuple[Any, ...]) -> int:
    if term[0] == "v":
        return 0
    return 1 + max(_term_depth(term[1]), _term_depth(term[2]))


def _term_nodes(term: tuple[Any, ...]) -> int:
    if term[0] == "v":
        return 1
    return 1 + _term_nodes(term[1]) + _term_nodes(term[2])


def _term_variables(term: tuple[Any, ...]) -> set[str]:
    if term[0] == "v":
        return {term[1]}
    return _term_variables(term[1]) | _term_variables(term[2])


def _enumerate_terms(variable_count: int, max_depth: int, max_terms: int) -> list[tuple[Any, ...]]:
    variables = [("v", name) for name in _variables(variable_count)]
    all_terms = list(variables)
    current = list(variables)
    seen = {_term_key(term) for term in all_terms}
    for _depth in range(1, max_depth + 1):
        next_level: list[tuple[Any, ...]] = []
        for left in all_terms:
            for right in all_terms:
                term = ("o", left, right)
                key = _term_key(term)
                if key not in seen:
                    seen.add(key)
                    next_level.append(term)
                    if len(all_terms) + len(next_level) > max_terms:
                        raise AxiomProposerError(
                            f"term budget exceeded: more than {max_terms} terms"
                        )
        all_terms.extend(next_level)
        if not next_level:
            break
    return sorted(all_terms, key=lambda t: (_term_nodes(t), _term_key(t)))


def _eval_recursive(term: tuple[Any, ...], assignment: dict[str, int],
                    example: dict[str, Any]) -> int:
    if term[0] == "v":
        return assignment[term[1]]
    left = _eval_recursive(term[1], assignment, example)
    right = _eval_recursive(term[2], assignment, example)
    size = example["carrier_size"]
    return example["operation_table"][left * size + right]


def _to_json_term(term: tuple[Any, ...], operation_id: str) -> dict[str, Any]:
    if term[0] == "v":
        return {"variable": term[1]}
    return {
        "apply": {
            "symbol": operation_id,
            "arguments": [
                _to_json_term(term[1], operation_id),
                _to_json_term(term[2], operation_id),
            ],
        }
    }


def _rename_term(term: tuple[Any, ...], mapping: dict[str, str]) -> tuple[Any, ...]:
    if term[0] == "v":
        return ("v", mapping[term[1]])
    return ("o", _rename_term(term[1], mapping), _rename_term(term[2], mapping))


def _canonical_equation(left: tuple[Any, ...], right: tuple[Any, ...],
                        operation_id: str) -> tuple[str, dict[str, Any], int, int]:
    names = sorted(_term_variables(left) | _term_variables(right))
    canonical_names = _variables(len(names))
    best: tuple[str, tuple[Any, ...], tuple[Any, ...]] | None = None
    for permutation in itertools.permutations(canonical_names):
        mapping = dict(zip(names, permutation))
        renamed_left = _rename_term(left, mapping)
        renamed_right = _rename_term(right, mapping)
        left_key = _term_key(renamed_left)
        right_key = _term_key(renamed_right)
        ordered = tuple(sorted((left_key, right_key)))
        key = "|".join(ordered)
        if best is None or key < best[0]:
            # Preserve the same lexical orientation as the key.
            if left_key <= right_key:
                best = (key, renamed_left, renamed_right)
            else:
                best = (key, renamed_right, renamed_left)
    assert best is not None
    key, canonical_left, canonical_right = best
    variables = list(canonical_names[:len(names)])
    formula = {
        "forall": {
            "variables": variables,
            "body": {
                "equals": [
                    _to_json_term(canonical_left, operation_id),
                    _to_json_term(canonical_right, operation_id),
                ]
            },
        }
    }
    return key, formula, max(_term_depth(left), _term_depth(right)), _term_nodes(left) + _term_nodes(right)


def _all_assignments(variable_count: int, size: int):
    return itertools.product(range(size), repeat=variable_count)


def _check_formula_on_example(formula: dict[str, Any], operation_id: str,
                              example: dict[str, Any], budget_remaining: int | None = None
                              ) -> tuple[bool | None, int, tuple[int, ...] | None]:
    binders = formula["forall"]["variables"]
    body = formula["forall"]["body"]["equals"]
    checks = 0
    for values in _all_assignments(len(binders), example["carrier_size"]):
        if budget_remaining is not None and checks >= budget_remaining:
            return None, checks, None
        assignment = dict(zip(binders, values))
        left = _eval_recursive(_json_to_term(body[0], operation_id), assignment, example)
        right = _eval_recursive(_json_to_term(body[1], operation_id), assignment, example)
        checks += 1
        if left != right:
            return False, checks, tuple(values)
    return True, checks, None


def _json_to_term(term: dict[str, Any], operation_id: str) -> tuple[Any, ...]:
    if "variable" in term:
        return ("v", term["variable"])
    apply = term["apply"]
    if apply["symbol"] != operation_id or len(apply["arguments"]) != 2:
        raise AxiomProposerError("internal formula references an unsupported operation")
    return ("o", _json_to_term(apply["arguments"][0], operation_id),
            _json_to_term(apply["arguments"][1], operation_id))


def _formula_digest(formula: dict[str, Any]) -> str:
    raw = json.dumps(formula, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def _proposal(formula: dict[str, Any], depth: int, nodes: int, proposer: str,
              checked_assignments: int = 0) -> dict[str, Any]:
    return {
        "proposal_id": "EQ-" + _formula_digest(formula),
        "proposer": proposer,
        "formula": formula,
        "max_term_depth": depth,
        "term_node_cost": nodes,
        "training_assignment_checks": checked_assignments,
        "status": "CONJECTURE_SUPPORTED_ON_TRAIN",
    }


def propose_pairwise(corpus: dict[str, Any], *, max_term_depth: int = 2,
                     variable_count: int = 3, max_terms: int = 500,
                     max_pair_checks: int = 100_000,
                     max_assignment_checks: int = 20_000_000,
                     max_proposals: int = 5_000) -> dict[str, Any]:
    """Proposer A: directly test each unordered term pair on all training models."""
    max_term_depth = _require_int(max_term_depth, "max_term_depth", 0)
    variable_count = _require_int(variable_count, "variable_count", 1)
    if max_term_depth > 2 or variable_count > 3:
        raise AxiomProposerError("v0.1 supports term depth <= 2 and variable_count <= 3")
    max_terms = _require_int(max_terms, "max_terms", 1)
    max_pair_checks = _require_int(max_pair_checks, "max_pair_checks", 1)
    max_assignment_checks = _require_int(max_assignment_checks, "max_assignment_checks", 1)
    max_proposals = _require_int(max_proposals, "max_proposals", 1)
    examples = [e for e in corpus["examples"] if e["partition"] == "train"]
    terms = _enumerate_terms(variable_count, max_term_depth, max_terms)
    proposals: dict[str, dict[str, Any]] = {}
    pairs_checked = assignments_checked = 0
    complete = True
    stop_reason = "term-pair grammar exhausted"
    for i, left in enumerate(terms):
        for right in terms[i + 1:]:
            if pairs_checked >= max_pair_checks:
                complete, stop_reason = False, "max_pair_checks exhausted"
                break
            key, formula, depth, nodes = _canonical_equation(left, right, corpus["operation_id"])
            if key in proposals:
                continue
            pairs_checked += 1
            holds = True
            used = 0
            binders = formula["forall"]["variables"]
            for example in examples:
                outcome, checks, _counterexample = _check_formula_on_example(
                    formula, corpus["operation_id"], example,
                    max_assignment_checks - assignments_checked,
                )
                assignments_checked += checks
                used += checks
                if outcome is None:
                    complete, stop_reason = False, "max_assignment_checks exhausted"
                    holds = False
                    break
                if not outcome:
                    holds = False
                    break
            if holds:
                proposals[key] = _proposal(formula, depth, nodes, PAIRWISE, used)
                if len(proposals) >= max_proposals:
                    complete, stop_reason = False, "max_proposals reached"
                    break
        if not complete:
            break
    ranked = sorted(proposals.values(), key=lambda p: (
        p["max_term_depth"], p["term_node_cost"], len(p["formula"]["forall"]["variables"]),
        p["proposal_id"],
    ))
    return {
        "proposer": PAIRWISE,
        "complete": complete,
        "stop_reason": stop_reason,
        "terms_generated": len(terms),
        "pair_checks": pairs_checked,
        "training_assignment_checks": assignments_checked,
        "proposals": ranked,
    }


def _compile_postfix(term: tuple[Any, ...], variable_index: dict[str, int]) -> list[tuple[str, int | None]]:
    """Compile a term into a stack program, used only by proposer B."""
    code: list[tuple[str, int | None]] = []
    stack = [("visit", term)]
    while stack:
        action, node = stack.pop()
        if action == "emit_op":
            code.append(("op", None))
        elif node[0] == "v":
            code.append(("var", variable_index[node[1]]))
        else:
            stack.append(("emit_op", node))
            stack.append(("visit", node[2]))
            stack.append(("visit", node[1]))
    return code


def _eval_postfix(code: list[tuple[str, int | None]], values: tuple[int, ...],
                  example: dict[str, Any]) -> int:
    """Independent iterative evaluator: no recursive term evaluation is shared."""
    stack: list[int] = []
    size = example["carrier_size"]
    table = example["operation_table"]
    for opcode, operand in code:
        if opcode == "var":
            assert operand is not None
            stack.append(values[operand])
        else:
            right = stack.pop()
            left = stack.pop()
            stack.append(table[left * size + right])
    if len(stack) != 1:
        raise AxiomProposerError("internal postfix term program is malformed")
    return stack[0]


def propose_fingerprints(corpus: dict[str, Any], *, max_term_depth: int = 2,
                          variable_count: int = 3, max_terms: int = 500,
                          max_pair_checks: int = 100_000,
                          max_term_function_evaluations: int = 20_000_000,
                          max_proposals: int = 5_000) -> dict[str, Any]:
    """Proposer B: group terms with identical complete training term-function vectors."""
    max_term_depth = _require_int(max_term_depth, "max_term_depth", 0)
    variable_count = _require_int(variable_count, "variable_count", 1)
    if max_term_depth > 2 or variable_count > 3:
        raise AxiomProposerError("v0.1 supports term depth <= 2 and variable_count <= 3")
    max_terms = _require_int(max_terms, "max_terms", 1)
    max_pair_checks = _require_int(max_pair_checks, "max_pair_checks", 1)
    max_term_function_evaluations = _require_int(
        max_term_function_evaluations, "max_term_function_evaluations", 1
    )
    max_proposals = _require_int(max_proposals, "max_proposals", 1)
    examples = [e for e in corpus["examples"] if e["partition"] == "train"]
    terms = _enumerate_terms(variable_count, max_term_depth, max_terms)
    variables = _variables(variable_count)
    variable_index = {name: index for index, name in enumerate(variables)}
    term_vectors: dict[str, list[tuple[int, ...]]] = {_term_key(term): [] for term in terms}
    assignment_count = 0
    term_function_evaluations = 0
    required_evaluations = len(terms) * sum(
        example["carrier_size"] ** variable_count for example in examples
    )
    if required_evaluations > max_term_function_evaluations:
        return {
            "proposer": FINGERPRINT,
            "complete": False,
            "stop_reason": "max_term_function_evaluations exhausted",
            "terms_generated": len(terms),
            "term_function_assignments": 0,
            "pair_checks": 0,
            "proposals": [],
        }
    for example in examples:
        assignments = list(_all_assignments(variable_count, example["carrier_size"]))
        assignment_count += len(assignments)
        for term in terms:
            program = _compile_postfix(term, variable_index)
            vector = tuple(_eval_postfix(program, values, example) for values in assignments)
            term_function_evaluations += len(assignments)
            term_vectors[_term_key(term)].append(vector)
    grouped: dict[tuple[Any, ...], list[tuple[Any, ...]]] = {}
    for term in terms:
        fingerprint = tuple(term_vectors[_term_key(term)])
        grouped.setdefault(fingerprint, []).append(term)

    proposals: dict[str, dict[str, Any]] = {}
    pairs_checked = 0
    complete = True
    stop_reason = "term-function partition exhausted"
    for equivalent_terms in grouped.values():
        equivalent_terms.sort(key=lambda t: (_term_nodes(t), _term_key(t)))
        for i, left in enumerate(equivalent_terms):
            for right in equivalent_terms[i + 1:]:
                if pairs_checked >= max_pair_checks:
                    complete, stop_reason = False, "max_pair_checks exhausted"
                    break
                pairs_checked += 1
                key, formula, depth, nodes = _canonical_equation(left, right, corpus["operation_id"])
                if key not in proposals:
                    proposals[key] = _proposal(formula, depth, nodes, FINGERPRINT, 0)
                    if len(proposals) >= max_proposals:
                        complete, stop_reason = False, "max_proposals reached"
                        break
            if not complete:
                break
        if not complete:
            break
    ranked = sorted(proposals.values(), key=lambda p: (
        p["max_term_depth"], p["term_node_cost"], len(p["formula"]["forall"]["variables"]),
        p["proposal_id"],
    ))
    return {
        "proposer": FINGERPRINT,
        "complete": complete,
        "stop_reason": stop_reason,
        "terms_generated": len(terms),
        "term_function_assignments": assignment_count * len(terms),
        "term_function_evaluations": term_function_evaluations,
        "pair_checks": pairs_checked,
        "proposals": ranked,
    }


def _formula_identity_key(formula: dict[str, Any]) -> str:
    return json.dumps(formula, sort_keys=True, separators=(",", ":"))


def _evaluate_holdout(proposals: list[dict[str, Any]], corpus: dict[str, Any],
                      max_assignment_checks: int) -> dict[str, Any]:
    heldout = [e for e in corpus["examples"] if e["partition"] == "heldout"]
    results: list[dict[str, Any]] = []
    total_checks = 0
    for proposal in proposals:
        surviving = True
        unresolved = False
        witnesses: list[dict[str, Any]] = []
        for example in heldout:
            outcome, checks, counterexample = _check_formula_on_example(
                proposal["formula"], corpus["operation_id"], example,
                max_assignment_checks - total_checks,
            )
            total_checks += checks
            if outcome is None:
                unresolved = True
                break
            if not outcome:
                surviving = False
                witnesses.append({
                    "example_id": example["id"],
                    "assignment": list(counterexample or ()),
                })
                break
        if unresolved:
            status = "UNRESOLVED_HOLDOUT_BUDGET"
        elif surviving:
            status = "SUPPORTED_ON_ALL_HELDOUT_EXAMPLES"
        else:
            status = "REFUTED_BY_HELDOUT_EXAMPLE"
        results.append({
            "proposal_id": proposal["proposal_id"],
            "status": status,
            "counterexamples": witnesses,
        })
        if total_checks >= max_assignment_checks:
            break
    return {"results": results, "assignment_checks": total_checks}


def _associativity_template(operation_id: str) -> dict[str, Any]:
    return {
        "forall": {
            "variables": ["x", "y", "z"],
            "body": {
                "equals": [
                    {"apply": {"symbol": operation_id, "arguments": [
                        {"apply": {"symbol": operation_id, "arguments": [
                            {"variable": "x"}, {"variable": "y"}
                        ]}},
                        {"variable": "z"},
                    ]}},
                    {"apply": {"symbol": operation_id, "arguments": [
                        {"variable": "x"},
                        {"apply": {"symbol": operation_id, "arguments": [
                            {"variable": "y"}, {"variable": "z"}
                        ]}},
                    ]}},
                ]
            },
        }
    }


def run_proposer_comparison(corpus: dict[str, Any], source_sha256: str, *,
                            max_term_depth: int = 2, variable_count: int = 3,
                            max_terms: int = 500, max_pair_checks: int = 100_000,
                            max_assignment_checks: int = 20_000_000,
                            max_proposals: int = 5_000) -> dict[str, Any]:
    """Run both proposers on training examples only, then score on held-out examples."""
    if not isinstance(source_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", source_sha256):
        raise AxiomProposerError("source_sha256 must be a lowercase SHA-256 digest")
    max_term_depth = _require_int(max_term_depth, "max_term_depth", 0)
    variable_count = _require_int(variable_count, "variable_count", 1)
    if variable_count > 3:
        raise AxiomProposerError("variable_count must be in [1, 3]")
    if max_term_depth > 2:
        raise AxiomProposerError("max_term_depth must be in [0, 2]")
    for name, value in (
        ("max_terms", max_terms), ("max_pair_checks", max_pair_checks),
        ("max_assignment_checks", max_assignment_checks), ("max_proposals", max_proposals),
    ):
        _require_int(value, name, 1)
    pairwise = propose_pairwise(
        corpus, max_term_depth=max_term_depth, variable_count=variable_count,
        max_terms=max_terms, max_pair_checks=max_pair_checks,
        max_assignment_checks=max_assignment_checks, max_proposals=max_proposals,
    )
    fingerprint = propose_fingerprints(
        corpus, max_term_depth=max_term_depth, variable_count=variable_count,
        max_terms=max_terms, max_pair_checks=max_pair_checks,
        max_term_function_evaluations=max_assignment_checks,
        max_proposals=max_proposals,
    )
    pairwise_by_key = {
        _formula_identity_key(p["formula"]): p for p in pairwise["proposals"]
    }
    fingerprint_by_key = {
        _formula_identity_key(p["formula"]): p for p in fingerprint["proposals"]
    }
    comparison_keys = sorted(set(pairwise_by_key) & set(fingerprint_by_key))
    common = [pairwise_by_key[key]["proposal_id"] for key in comparison_keys]

    # Fixed lookup is an intentionally non-adaptive baseline, not a discovery proposer.
    lookup = _proposal(
        _associativity_template(corpus["operation_id"]), 2, 10, LOOKUP, 0
    )
    lookup_eval = _evaluate_holdout([lookup], corpus, max_assignment_checks)
    all_proposals = pairwise["proposals"] + fingerprint["proposals"] + [lookup]
    holdout_eval = _evaluate_holdout(all_proposals, corpus, max_assignment_checks)

    return {
        "schema_id": "UMSD-GEN-PROPOSER-RESULT",
        "schema_version": "0.1.0",
        "corpus_id": corpus["corpus_id"],
        "source_sha256": source_sha256,
        "operation_id": corpus["operation_id"],
        "training_example_ids": corpus["training_ids"],
        "heldout_example_ids": corpus["heldout_ids"],
        "heldout_examples_excluded_from_proposal_generation": True,
        "grammar": {
            "term_language": "variables and one binary operation",
            "max_term_depth": max_term_depth,
            "variable_count": variable_count,
            "max_terms": max_terms,
        },
        "budgets": {
            "max_pair_checks_per_proposer": max_pair_checks,
            "max_assignment_checks_per_proposer": max_assignment_checks,
            "max_proposals_per_proposer": max_proposals,
        },
        "proposers": [pairwise, fingerprint],
        "algorithmic_agreement": {
            "common_proposal_count": len(common),
            "common_proposal_ids": common,
            "agreement_scope": "same frozen term grammar and training examples; algorithmically distinct evaluation/search paths, not independent scientific review",
        },
        "fixed_lookup_baseline": {
            **lookup,
            "heldout_result": lookup_eval["results"][0]["status"] if lookup_eval["results"] else "UNRESOLVED_HOLDOUT_BUDGET",
        },
        "heldout_evaluation": holdout_eval,
        "assurance_boundary": (
            "Every proposed identity is only a conjecture supported by the finite training examples. "
            "Held-out survival is finite evidence, not proof for all algebras. "
            "The two proposers share one grammar and evidence corpus; agreement is not independent verification. "
            "The fixed associativity lookup is a baseline, not a discovery result."
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--max-term-depth", type=int, default=2)
    parser.add_argument("--variable-count", type=int, default=3)
    parser.add_argument("--max-terms", type=int, default=500)
    parser.add_argument("--max-pair-checks", type=int, default=100_000)
    parser.add_argument("--max-assignment-checks", type=int, default=20_000_000)
    parser.add_argument("--max-proposals", type=int, default=5_000)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    corpus, digest = load_observation_corpus(args.corpus)
    result = run_proposer_comparison(
        corpus, digest, max_term_depth=args.max_term_depth,
        variable_count=args.variable_count, max_terms=args.max_terms,
        max_pair_checks=args.max_pair_checks,
        max_assignment_checks=args.max_assignment_checks,
        max_proposals=args.max_proposals,
    )
    rendered = json.dumps(result, indent=2, sort_keys=True)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
