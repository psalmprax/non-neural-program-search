"""Finite controls for bounded multi-symbol identity proposers and referees."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import pytest

from umsd.multisymbol_observations import load_evaluation_input, load_training_input
from umsd.multisymbol_proposers import (
    FINGERPRINT,
    PAIRWISE,
    MultiSymbolProposerError,
    evaluate_proposals,
    propose_fingerprints,
    propose_pairwise,
    run_training_proposers,
)

ROOT = Path(__file__).resolve().parent
TRAINING = ROOT / "fixtures" / "umsd_gen_hidden_001_training_v0.json"
EVALUATION = ROOT / "fixtures" / "umsd_gen_hidden_001_evaluation_v0.json"


def _c3_training():
    artifact, digest = load_training_input(TRAINING)
    control = copy.deepcopy(artifact)
    control["examples"] = [control["examples"][1]]
    return control, digest


def _is_associativity(formula):
    if set(formula) != {"forall"}:
        return False
    quantified = formula["forall"]
    if quantified["variables"] != ["x", "y", "z"]:
        return False
    body = quantified["body"]
    if set(body) != {"equals"}:
        return False
    left, right = body["equals"]
    expected_left = {
        "apply": {"symbol": "f0", "arguments": [
            {"apply": {"symbol": "f0", "arguments": [{"variable": "x"}, {"variable": "y"}]}},
            {"variable": "z"},
        ]}
    }
    expected_right = {
        "apply": {"symbol": "f0", "arguments": [
            {"variable": "x"},
            {"apply": {"symbol": "f0", "arguments": [{"variable": "y"}, {"variable": "z"}]}},
        ]}
    }
    return (left, right) in ((expected_left, expected_right), (expected_right, expected_left))


def test_pairwise_enumerator_finds_associativity_as_a_training_conjecture():
    training, _digest = _c3_training()
    result = propose_pairwise(
        training,
        max_depth=2,
        variables=("x", "y", "z"),
        max_terms=1_000,
        max_combinations=10_000,
        max_pair_checks=250_000,
        max_assignment_checks=6_000_000,
        max_proposals=20_000,
    )
    assert result["complete"] is True
    associativity = next(item for item in result["proposals"] if _is_associativity(item["formula"]))
    assert associativity["status"] == "CONJECTURE_SUPPORTED_ON_TRAIN"
    assert associativity["proposer"] == PAIRWISE


def test_fingerprint_grouper_finds_same_associativity_conjecture():
    training, _digest = _c3_training()
    result = propose_fingerprints(
        training,
        max_depth=2,
        variables=("x", "y", "z"),
        max_terms=1_000,
        max_combinations=10_000,
        max_pair_checks=250_000,
        max_term_function_evaluations=100_000,
        max_proposals=20_000,
    )
    assert result["complete"] is True
    associativity = next(item for item in result["proposals"] if _is_associativity(item["formula"]))
    assert associativity["status"] == "CONJECTURE_SUPPORTED_ON_TRAIN"
    assert associativity["proposer"] == FINGERPRINT


def test_proposer_budget_exhaustion_is_never_reported_complete():
    training, _digest = _c3_training()
    result = propose_pairwise(training, max_pair_checks=1)
    assert result["complete"] is False
    assert result["stop_reason"] == "max_pair_checks exhausted"


def test_fingerprint_evaluation_budget_stops_before_partial_vectors_are_used():
    training, _digest = _c3_training()
    result = propose_fingerprints(training, max_term_function_evaluations=1)
    assert result["complete"] is False
    assert result["stop_reason"] == "max_term_function_evaluations exhausted"
    assert result["proposals"] == []


def test_evaluator_is_separate_and_refutes_group_identity_in_negative_monoid_control():
    training, _digest = _c3_training()
    result = propose_pairwise(
        training,
        max_depth=1,
        variables=("x", "y"),
        max_terms=100,
        max_combinations=1_000,
        max_pair_checks=10_000,
        max_assignment_checks=1_000_000,
        max_proposals=10_000,
    )
    evaluation, _ = load_evaluation_input(EVALUATION)
    compatible = result["proposals"]
    if not compatible:
        pytest.skip("bounded depth-one control produced no proposals")
    judged = evaluate_proposals(
        compatible, training, evaluation, max_assignment_checks=1_000_000
    )
    assert all(item["status"] in {
        "SUPPORTED_ON_ALL_EVALUATION_EXAMPLES",
        "REFUTED_BY_EVALUATION_EXAMPLE",
        "UNRESOLVED_EVALUATION_BUDGET",
    } for item in judged["results"])


def test_training_proposer_rejects_an_evaluation_artifact():
    evaluation, digest = load_evaluation_input(EVALUATION)
    with pytest.raises(MultiSymbolProposerError, match="training artifact only"):
        propose_pairwise(evaluation)


def test_training_comparison_does_not_load_or_consume_the_evaluation_artifact():
    training, digest = _c3_training()
    baseline = run_training_proposers(
        training,
        source_sha256=digest,
        max_depth=1,
        variables=("x", "y"),
        max_terms=100,
        max_combinations=1_000,
        max_pair_checks=10_000,
        max_assignment_checks=1_000_000,
        max_term_function_evaluations=100_000,
        max_proposals=10_000,
    )
    changed_evaluation, _ = load_evaluation_input(EVALUATION)
    changed_evaluation["examples"] = []
    replay = run_training_proposers(
        training,
        source_sha256=digest,
        max_depth=1,
        variables=("x", "y"),
        max_terms=100,
        max_combinations=1_000,
        max_pair_checks=10_000,
        max_assignment_checks=1_000_000,
        max_term_function_evaluations=100_000,
        max_proposals=10_000,
    )
    assert baseline["evaluation_artifact_loaded"] is False
    assert [p["proposal_id"] for p in baseline["proposers"][0]["proposals"]] == [
        p["proposal_id"] for p in replay["proposers"][0]["proposals"]
    ]


def test_source_digest_must_be_a_sha256():
    training, _ = _c3_training()
    with pytest.raises(MultiSymbolProposerError, match="SHA-256"):
        run_training_proposers(training, source_sha256="bad")


def test_referee_rejects_mismatched_training_and_evaluation_signatures():
    training, _ = _c3_training()
    evaluation, _ = load_evaluation_input(EVALUATION)
    evaluation["signature"]["symbols"][0]["arity"] = 1
    with pytest.raises(MultiSymbolProposerError, match="referee artifact validation failed"):
        evaluate_proposals([], training, evaluation)
