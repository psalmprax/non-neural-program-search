"""Fail-closed tests for explicit UMSD-GEN candidate assembly."""
from __future__ import annotations

import copy
from pathlib import Path

import pytest

from umsd.multisymbol_observations import load_evaluation_input, load_training_input
from umsd.multisymbol_proposers import run_training_proposers
from umsd.multisymbol_candidate_package import (
    CandidatePackageError,
    assemble_candidate_document,
    render_candidate_lean_module,
)

ROOT = Path(__file__).resolve().parent
TRAINING = ROOT / "fixtures" / "umsd_gen_hidden_001_training_v0.json"


def _inputs():
    training, digest = load_training_input(TRAINING)
    result = run_training_proposers(
        training,
        source_sha256=digest,
        max_depth=1,
        variables=("x", "y"),
        max_terms=100,
        max_combinations=1_000,
        max_pair_checks=10_000,
        max_assignment_checks=100_000,
        max_term_function_evaluations=100_000,
        max_proposals=10_000,
    )
    return training, digest, result


def _assemble(training, digest, result, proposal_id):
    return assemble_candidate_document(
        training,
        result,
        selected_proposal_ids=[proposal_id],
        source_sha256=digest,
        candidate_id="HIDDEN-001-EXPLICIT-SELECTION-001",
        definition_name="Explicitly selected finite-table candidate",
        source_license_status="repository_fixture_license_status_not_independently_verified",
    )


def test_assembler_requires_explicit_selection_and_emits_valid_candidate():
    training, digest, result = _inputs()
    proposal = result["proposers"][0]["proposals"][0]
    candidate = _assemble(training, digest, result, proposal["proposal_id"])
    assert candidate["candidate_status"] == "PROPOSED_CANDIDATE"
    assert len(candidate["axioms"]) == 1
    assert candidate["axioms"][0]["formula"] == proposal["formula"]
    assert any("independent_training_recheck=passed" in item
               for item in candidate["provenance"]["source_references"])
    assert candidate["predicted_consequences"] == []


def test_assembler_rejects_unknown_selection_and_wrong_source_digest():
    training, digest, result = _inputs()
    with pytest.raises(CandidatePackageError, match="unknown proposal IDs"):
        _assemble(training, digest, result, "MSEQ-0000000000000000")
    proposal_id = result["proposers"][0]["proposals"][0]["proposal_id"]
    with pytest.raises(CandidatePackageError, match="does not match the supplied training artifact digest"):
        assemble_candidate_document(
            training, result, selected_proposal_ids=[proposal_id],
            source_sha256="0" * 64,
            candidate_id="HIDDEN-001-EXPLICIT-SELECTION-001",
            definition_name="Candidate",
            source_license_status="not_verified",
        )


def test_assembler_rejects_result_that_claims_evaluation_data_was_loaded():
    training, digest, result = _inputs()
    proposal_id = result["proposers"][0]["proposals"][0]["proposal_id"]
    contaminated = copy.deepcopy(result)
    contaminated["evaluation_artifact_loaded"] = True
    with pytest.raises(CandidatePackageError, match="must be exactly false"):
        _assemble(training, digest, contaminated, proposal_id)


def test_assembler_rejects_a_selected_equation_that_fails_training_recheck():
    training, digest, result = _inputs()
    corrupted = copy.deepcopy(result)
    proposal = corrupted["proposers"][0]["proposals"][0]
    # This identity holds on the C2 control but fails on the C3 training table.
    formula = {
        "forall": {
            "variables": ["x"],
            "body": {
                "equals": [
                    {"apply": {"symbol": "f0", "arguments": [
                        {"variable": "x"}, {"variable": "x"}
                    ]}},
                    {"constant": "c0"},
                ]
            },
        }
    }
    import hashlib
    import json
    proposal["formula"] = formula
    proposal["proposal_id"] = "MSEQ-" + hashlib.sha256(
        json.dumps(formula, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()[:16]
    proposal_id = proposal["proposal_id"]
    with pytest.raises(CandidatePackageError, match="independent training recheck found a counterexample"):
        _assemble(training, digest, corrupted, proposal_id)


def test_assembler_refuses_evaluation_partition_input():
    training, digest, result = _inputs()
    evaluation, _evaluation_digest = load_evaluation_input(
        ROOT / "fixtures" / "umsd_gen_hidden_001_evaluation_v0.json"
    )
    proposal_id = result["proposers"][0]["proposals"][0]["proposal_id"]
    with pytest.raises(CandidatePackageError, match="training artifact validation failed"):
        _assemble(evaluation, digest, result, proposal_id)


def test_rendered_lean_candidate_uses_assumption_fields_not_global_axioms_or_theorems():
    training, digest, result = _inputs()
    proposal = result["proposers"][0]["proposals"][0]
    candidate = _assemble(training, digest, result, proposal["proposal_id"])
    rendered = render_candidate_lean_module(candidate, source_sha256=digest)
    assert "structure CandidateStructure" in rendered
    assert "Explicit candidate assumption AX-MSEQ-" in rendered
    assert not any(
        line.lstrip().startswith(("axiom ", "theorem "))
        for line in rendered.splitlines()
    )
