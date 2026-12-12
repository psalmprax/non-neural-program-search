"""Explicit-selection bridge from training conjectures to UMSD-GEN candidates.

The assembler is deliberately not a package learner: it requires proposal IDs
chosen by an external caller, rechecks every selected equation against the
training tables, and emits PROPOSED_CANDIDATE records. It never loads held-out
observations and never promotes finite support to a theorem.
"""
from __future__ import annotations

import copy
import hashlib
import itertools
import json
import re
from typing import Any, Sequence

from .generative_schema import validate_candidate_document
from .lean_import import render_lean_module
from .multisymbol_observations import (
    MultiSymbolObservationError,
    validate_observation_artifact,
)
from .multisymbol_proposers import (
    FINGERPRINT,
    PAIRWISE,
    RESULT_SCHEMA_ID,
    RESULT_SCHEMA_VERSION,
)
from .multisymbol_terms import MultiSymbolTermError, validate_term

SCHEMA_ID = "UMSD-GEN-CANDIDATE"
SCHEMA_VERSION = "1.1.0"
_PROPOSER_NAMES = {PAIRWISE, FINGERPRINT}
_IDENTIFIER = re.compile(r"^[A-Za-z][A-Za-z0-9_.:-]*$")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")


class CandidatePackageError(ValueError):
    """Raised when proposal provenance, selection, rechecking or packaging fails."""


def _fail(path: str, message: str) -> None:
    raise CandidatePackageError(f"{path}: {message}")


def _require_int(value: Any, path: str, minimum: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        _fail(path, f"must be an integer >= {minimum}")
    return value


def _require_text(value: Any, path: str) -> str:
    if not isinstance(value, str) or not value.strip():
        _fail(path, "must be a non-empty string")
    return value


def _to_term(value: Any, path: str) -> tuple[Any, ...]:
    if not isinstance(value, dict) or len(value) != 1:
        _fail(path, "term must contain exactly one variable, constant or apply constructor")
    if "variable" in value:
        name = _require_text(value["variable"], f"{path}.variable")
        return ("variable", name)
    if "constant" in value:
        name = _require_text(value["constant"], f"{path}.constant")
        return ("constant", name)
    if "apply" in value:
        application = value["apply"]
        if not isinstance(application, dict) or set(application) != {"symbol", "arguments"}:
            _fail(f"{path}.apply", "must contain exactly symbol and arguments")
        symbol = _require_text(application["symbol"], f"{path}.apply.symbol")
        arguments = application["arguments"]
        if not isinstance(arguments, list):
            _fail(f"{path}.apply.arguments", "must be a list")
        return ("apply", symbol, tuple(
            _to_term(item, f"{path}.apply.arguments[{index}]")
            for index, item in enumerate(arguments)
        ))
    _fail(path, "unsupported term constructor")


def _parse_formula(formula: Any, artifact: dict[str, Any]) -> tuple[dict[str, Any], tuple[str, ...], tuple[Any, ...], tuple[Any, ...]]:
    if not isinstance(formula, dict) or len(formula) != 1:
        _fail("proposal.formula", "must be a universally quantified equality")
    if "forall" in formula:
        quantifier = formula["forall"]
        if not isinstance(quantifier, dict) or set(quantifier) != {"variables", "body"}:
            _fail("proposal.formula.forall", "must contain exactly variables and body")
        raw_variables = quantifier["variables"]
        if not isinstance(raw_variables, list) or not 1 <= len(raw_variables) <= 3:
            _fail("proposal.formula.forall.variables", "must contain one to three variables")
        variables = tuple(
            _require_text(name, f"proposal.formula.forall.variables[{index}]")
            for index, name in enumerate(raw_variables)
        )
        if len(set(variables)) != len(variables):
            _fail("proposal.formula.forall.variables", "must be unique")
        body = quantifier["body"]
    else:
        variables = ()
        body = formula
    if not isinstance(body, dict) or set(body) != {"equals"}:
        _fail("proposal.formula", "only universally quantified equality formulas are supported")
    equality = body["equals"]
    if not isinstance(equality, list) or len(equality) != 2:
        _fail("proposal.formula.equals", "must contain exactly two terms")
    left = _to_term(equality[0], "proposal.formula.equals[0]")
    right = _to_term(equality[1], "proposal.formula.equals[1]")
    try:
        left = validate_term(left, artifact, variables=variables)
        right = validate_term(right, artifact, variables=variables)
    except MultiSymbolTermError as exc:
        raise CandidatePackageError(f"proposal contains an ill-typed term: {exc}") from exc
    return copy.deepcopy(formula), variables, left, right


def _evaluate_term(
    term: tuple[Any, ...],
    assignment: dict[str, int],
    size: int,
    tables: dict[str, dict[str, Any]],
) -> int:
    if term[0] == "variable":
        return assignment[term[1]]
    if term[0] == "constant":
        return tables[term[1]]["value"]
    arguments = tuple(
        _evaluate_term(argument, assignment, size, tables)
        for argument in term[2]
    )
    index = 0
    for argument in arguments:
        index = index * size + argument
    return tables[term[1]]["values"][index]


def _formula_digest(formula: dict[str, Any]) -> str:
    encoded = json.dumps(formula, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()[:16]


def assemble_candidate_document(
    training_artifact: dict[str, Any],
    proposer_result: dict[str, Any],
    *,
    selected_proposal_ids: Sequence[str],
    source_sha256: str,
    candidate_id: str,
    definition_name: str,
    source_license_status: str,
    source_references: Sequence[str] = (),
    max_recheck_assignment_checks: int = 1_000_000,
) -> dict[str, Any]:
    """Assemble one explicitly selected candidate and independently recheck it.

    `source_sha256` must be the raw-byte digest returned by
    `load_training_input`; the caller is responsible for preserving that
    file-to-digest chain. The proposer result must carry the same digest.
    """
    try:
        artifact = validate_observation_artifact(
            training_artifact, expected_partition="training"
        )
    except MultiSymbolObservationError as exc:
        raise CandidatePackageError(f"training artifact validation failed: {exc}") from exc

    if not isinstance(source_sha256, str) or not _SHA256.fullmatch(source_sha256):
        _fail("source_sha256", "must be a lowercase SHA-256 digest")
    if not isinstance(proposer_result, dict):
        _fail("proposer_result", "must be an object")
    if proposer_result.get("schema_id") != RESULT_SCHEMA_ID:
        _fail("proposer_result.schema_id", "unsupported proposer result schema")
    if proposer_result.get("schema_version") != RESULT_SCHEMA_VERSION:
        _fail("proposer_result.schema_version", "unsupported proposer result version")
    if proposer_result.get("corpus_id") != artifact["corpus_id"]:
        _fail("proposer_result.corpus_id", "does not match the training artifact")
    if proposer_result.get("artifact_id") != artifact["artifact_id"]:
        _fail("proposer_result.artifact_id", "does not match the training artifact")
    if proposer_result.get("training_example_ids") != [item["id"] for item in artifact["examples"]]:
        _fail("proposer_result.training_example_ids", "does not exactly match the training artifact")
    if proposer_result.get("evaluation_artifact_loaded") is not False:
        _fail("proposer_result.evaluation_artifact_loaded", "must be exactly false")
    if proposer_result.get("source_sha256") != source_sha256:
        _fail("proposer_result.source_sha256", "does not match the supplied training artifact digest")

    _require_int(max_recheck_assignment_checks, "max_recheck_assignment_checks", 1)
    if not isinstance(candidate_id, str) or not _IDENTIFIER.fullmatch(candidate_id):
        _fail("candidate_id", "must be a schema-compatible identifier")
    _require_text(definition_name, "definition_name")
    _require_text(source_license_status, "source_license_status")
    if not isinstance(source_references, (list, tuple)):
        _fail("source_references", "must be a sequence of non-empty strings")
    explicit_references = [
        _require_text(item, f"source_references[{index}]")
        for index, item in enumerate(source_references)
    ]

    grammar = proposer_result.get("grammar")
    if not isinstance(grammar, dict) or not isinstance(grammar.get("variables"), list):
        _fail("proposer_result.grammar", "must contain a variable list")
    grammar_variables = grammar["variables"]
    if not 1 <= len(grammar_variables) <= 3 or any(
        not isinstance(item, str) or not _IDENTIFIER.fullmatch(item)
        for item in grammar_variables
    ) or len(set(grammar_variables)) != len(grammar_variables):
        _fail("proposer_result.grammar.variables", "must contain one to three unique identifiers")
    for field in ("max_term_depth", "max_terms", "max_combinations"):
        _require_int(grammar.get(field), f"proposer_result.grammar.{field}", 0 if field == "max_term_depth" else 1)
    budget_record = proposer_result.get("budgets")
    if not isinstance(budget_record, dict):
        _fail("proposer_result.budgets", "must be an object")
    for field in (
        "max_pair_checks", "max_assignment_checks",
        "max_term_function_evaluations", "max_proposals",
    ):
        _require_int(budget_record.get(field), f"proposer_result.budgets.{field}", 1)

    proposer_runs = proposer_result.get("proposers")
    if not isinstance(proposer_runs, list) or len(proposer_runs) != 2:
        _fail("proposer_result.proposers", "must contain exactly the pairwise and fingerprint runs")
    runs_by_name: dict[str, dict[str, Any]] = {}
    proposal_index: dict[str, dict[str, Any]] = {}
    proposal_sources: dict[str, set[str]] = {}
    for run_index, run in enumerate(proposer_runs):
        if not isinstance(run, dict):
            _fail(f"proposer_result.proposers[{run_index}]", "must be an object")
        name = run.get("proposer")
        if not isinstance(name, str) or name not in _PROPOSER_NAMES or name in runs_by_name:
            _fail(f"proposer_result.proposers[{run_index}].proposer", "must identify one unique supported proposer")
        runs_by_name[name] = run
        if not isinstance(run.get("complete"), bool):
            _fail(f"proposer_result.proposers[{run_index}].complete", "must be boolean")
        _require_text(run.get("stop_reason"), f"proposer_result.proposers[{run_index}].stop_reason")
        proposals = run.get("proposals")
        if not isinstance(proposals, list):
            _fail(f"proposer_result.proposers[{run_index}].proposals", "must be a list")
        seen_ids: set[str] = set()
        for proposal_index_in_run, proposal in enumerate(proposals):
            path = f"proposer_result.proposers[{run_index}].proposals[{proposal_index_in_run}]"
            if not isinstance(proposal, dict):
                _fail(path, "must be an object")
            proposal_id = proposal.get("proposal_id")
            if not isinstance(proposal_id, str) or not proposal_id.startswith("MSEQ-"):
                _fail(f"{path}.proposal_id", "must be a multi-symbol proposer identifier")
            if proposal_id in seen_ids:
                _fail(f"{path}.proposal_id", "duplicate proposal identifier in one proposer result")
            seen_ids.add(proposal_id)
            if proposal.get("proposer") != name:
                _fail(f"{path}.proposer", "does not match its containing proposer run")
            if proposal.get("status") != "CONJECTURE_SUPPORTED_ON_TRAIN":
                _fail(f"{path}.status", "only training-supported conjectures may be selected")
            formula = proposal.get("formula")
            if not isinstance(formula, dict) or proposal_id != "MSEQ-" + _formula_digest(formula):
                _fail(f"{path}.proposal_id", "does not match the canonical formula digest")
            for field in ("max_term_depth", "term_node_cost", "training_assignment_checks"):
                _require_int(proposal.get(field), f"{path}.{field}")
            _parse_formula(formula, artifact)
            prior = proposal_index.get(proposal_id)
            if prior is not None and prior["formula"] != formula:
                _fail(f"{path}.formula", "same proposal identifier maps to different formulas")
            if prior is None:
                proposal_index[proposal_id] = proposal
            proposal_sources.setdefault(proposal_id, set()).add(name)

    if set(runs_by_name) != _PROPOSER_NAMES:
        _fail("proposer_result.proposers", "both supported proposer algorithms must be present")
    if not isinstance(selected_proposal_ids, (list, tuple)) or not selected_proposal_ids:
        _fail("selected_proposal_ids", "must be a non-empty explicit list or tuple")
    selected = list(selected_proposal_ids)
    if any(not isinstance(item, str) or not item for item in selected):
        _fail("selected_proposal_ids", "every selected ID must be a non-empty string")
    if len(set(selected)) != len(selected):
        _fail("selected_proposal_ids", "must not contain duplicates")
    missing = [item for item in selected if item not in proposal_index]
    if missing:
        _fail("selected_proposal_ids", f"unknown proposal IDs: {missing}")

    assignment_checks = 0
    recheck_counts: dict[str, int] = {}
    axioms: list[dict[str, Any]] = []
    for proposal_id in selected:
        proposal = proposal_index[proposal_id]
        formula, variables, left, right = _parse_formula(proposal["formula"], artifact)
        counterexample = None
        proposal_checks = 0
        for example in artifact["examples"]:
            size = example["carrier_size"]
            tables = {
                item["symbol_id"]: item for item in example["interpretations"]
            }
            assignments = itertools.product(range(size), repeat=len(variables))
            for values in assignments:
                if assignment_checks >= max_recheck_assignment_checks:
                    _fail(
                        "training_recheck",
                        "max_recheck_assignment_checks exhausted; no candidate was emitted",
                    )
                assignment = dict(zip(variables, values))
                lhs = _evaluate_term(left, assignment, size, tables)
                rhs = _evaluate_term(right, assignment, size, tables)
                assignment_checks += 1
                proposal_checks += 1
                if lhs != rhs:
                    counterexample = {
                        "example_id": example["id"],
                        "assignment": list(values),
                        "left_value": lhs,
                        "right_value": rhs,
                    }
                    break
            if counterexample is not None:
                break
        if counterexample is not None:
            _fail(
                f"selected_proposal_ids[{proposal_id}]",
                "independent training recheck found a counterexample "
                + json.dumps(counterexample, sort_keys=True),
            )
        recheck_counts[proposal_id] = proposal_checks
        axiom_id = "AX-" + proposal_id
        axioms.append({
            "id": axiom_id,
            "kind": "axiom",
            "label": "Explicitly selected finite-training conjecture " + proposal_id,
            "formula": formula,
        })

    signature_symbols = []
    for symbol in artifact["signature"]["symbols"]:
        signature_symbols.append({
            "id": symbol["id"],
            "kind": "constant" if symbol["kind"] == "constant" else "function",
            "input_sorts": [artifact["signature"]["carrier_sort"]] * symbol["arity"],
            "output_sort": artifact["signature"]["carrier_sort"],
        })

    result_digest = hashlib.sha256(
        json.dumps(proposer_result, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    provenance_references = list(explicit_references)
    provenance_references.extend([
        "training_artifact_sha256:" + source_sha256,
        "proposer_result_canonical_json_sha256:" + result_digest,
        "training_example_ids:" + ",".join(item["id"] for item in artifact["examples"]),
    ])
    for proposal_id in selected:
        provenance_references.append(
            "selected_proposal:" + proposal_id
            + ";sources=" + ",".join(sorted(proposal_sources[proposal_id]))
            + ";independent_training_recheck=passed"
            + ";assignment_checks=" + str(recheck_counts[proposal_id])
        )
    stopping = {
        "assembly": "explicit selection only; no automatic ranking, selection or promotion",
        "proposer_result_authentication": (
            "canonical JSON digest identifies the supplied result object but does not "
            "authenticate that either proposer actually executed"
        ),
        "source_digest_boundary": (
            "source SHA-256 is caller-supplied and matched to the result; caller must "
            "obtain it from load_training_input for a file-to-digest chain"
        ),
        "pairwise": {
            "complete": runs_by_name[PAIRWISE].get("complete"),
            "stop_reason": runs_by_name[PAIRWISE].get("stop_reason"),
        },
        "fingerprint": {
            "complete": runs_by_name[FINGERPRINT].get("complete"),
            "stop_reason": runs_by_name[FINGERPRINT].get("stop_reason"),
        },
        "recheck": "all selected equations passed every declared training assignment",
    }

    candidate = {
        "schema_id": SCHEMA_ID,
        "schema_version": SCHEMA_VERSION,
        "candidate_id": candidate_id,
        "candidate_status": "PROPOSED_CANDIDATE",
        "ambient": {
            "logic": "first_order_equality",
            "carrier_sort": artifact["signature"]["carrier_sort"],
            "nonempty_carrier": True,
        },
        "signature": {
            "sorts": [{
                "id": artifact["signature"]["carrier_sort"],
                "kind": "uninterpreted",
            }],
            "symbols": signature_symbols,
        },
        "definition": {
            "name": definition_name,
            "kind": "axiom_characterized_structure",
            "primitive_symbols": [item["id"] for item in artifact["signature"]["symbols"]],
            "extends": [],
        },
        "axioms": axioms,
        "maps": [],
        "equivalences": [],
        "derived_constructions": [],
        "predicted_consequences": [],
        "provenance": {
            "source_corpus": [
                artifact["corpus_id"],
                "artifact_id:" + artifact["artifact_id"],
            ],
            "source_references": provenance_references,
            "source_license_status": source_license_status,
            "extraction_method": (
                "explicit_proposal_id_selection_followed_by_independent_exhaustive_"
                "finite_training_recheck"
            ),
            "search_grammar": (
                "typed one-sorted finite-algebra term grammar; grammar="
                + json.dumps(proposer_result["grammar"], sort_keys=True, separators=(",", ":"))
                + "; proposer_budgets="
                + json.dumps(budget_record, sort_keys=True, separators=(",", ":"))
            ),
            "proposer": {
                "name": "UMSD-GEN-MULTISYMBOL-PAIRWISE-AND-FINGERPRINT",
                "version": RESULT_SCHEMA_VERSION,
            },
            "seed": None,
            "compute_budget": {
                "unit": "training_assignment_rechecks",
                "limit": max_recheck_assignment_checks,
            },
            "stopping_reason": json.dumps(stopping, sort_keys=True, separators=(",", ":")),
        },
    }
    try:
        validate_candidate_document(candidate)
    except Exception as exc:
        raise CandidatePackageError(f"assembled candidate failed UMSD-GEN schema validation: {exc}") from exc
    return candidate


def render_candidate_lean_module(
    candidate: dict[str, Any],
    *,
    source_sha256: str,
) -> str:
    """Render a schema-validated candidate into Lean structure fields."""
    try:
        validate_candidate_document(candidate)
        return render_lean_module([candidate], source_sha256)
    except Exception as exc:
        raise CandidatePackageError(f"candidate Lean rendering failed: {exc}") from exc
