"""Bounded finite-model and countermodel controls for UMSD-GEN schema v1.1."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from umsd.finite_models import (
    COUNTERMODEL_FOUND,
    FINITE_MODEL_FOUND,
    NO_AXIOM_MODEL_FOUND_WITHIN_BOUND,
    NO_COUNTERMODEL_FOUND_WITHIN_BOUND,
    NO_MODEL_FOUND_WITHIN_BOUND,
    NO_PROOF_CLAIM,
    PROVED_THEOREM_CONFLICT,
    UNVERIFIED_PROOF_METADATA,
    UNRESOLVED_BUDGET,
    FiniteModelSearchError,
    search_finite_models,
)

ROOT = Path(__file__).resolve().parent
FIXTURE = ROOT / "fixtures" / "umsd_generative_candidates_v1.json"


def read_candidate(name: str) -> dict:
    corpus = json.loads(FIXTURE.read_text(encoding="utf-8"))
    return next(
        item for item in corpus["candidates"]
        if item["definition"]["name"] == name
    )


def test_finite_search_finds_nontrivial_semigroup_and_refutes_identity_conjecture():
    candidate = read_candidate("Semigroup")
    result = search_finite_models(
        candidate,
        min_carrier_size=2,
        max_carrier_size=2,
    )
    assert result.status == FINITE_MODEL_FOUND
    assert result.search_complete is True
    assert result.interpretations_examined == 16  # 2^(2^2) binary operation tables
    assert result.model_witness is not None
    assert result.model_witness.carrier_size == 2
    assert result.model_witness.symbols[0].values == (0, 0, 0, 0)

    assert len(result.consequences) == 1
    counterexample = result.consequences[0]
    assert counterexample.consequence_id == "CONJ-SEMIGROUP-RIGHT-IDENTITY-EXISTS"
    assert counterexample.status == COUNTERMODEL_FOUND
    assert counterexample.declared_consequence_status == "conjecture"
    assert counterexample.proof_metadata_assessment == NO_PROOF_CLAIM
    assert counterexample.witness is not None
    assert counterexample.witness.carrier_size == 2
    assert counterexample.witness.symbols[0].values == (0, 0, 0, 0)


def test_monoid_identity_uniqueness_has_no_finite_countermodel_at_size_two():
    result = search_finite_models(
        read_candidate("Monoid"),
        min_carrier_size=2,
        max_carrier_size=2,
    )
    assert result.status == FINITE_MODEL_FOUND
    assert result.search_complete is True
    assert result.models_found > 0
    assert result.consequences[0].status == NO_COUNTERMODEL_FOUND_WITHIN_BOUND
    assert result.consequences[0].witness is None


def test_group_left_cancellation_has_no_finite_countermodel_at_size_two():
    result = search_finite_models(
        read_candidate("Group"),
        min_carrier_size=2,
        max_carrier_size=2,
    )
    assert result.status == FINITE_MODEL_FOUND
    assert result.search_complete is True
    assert result.models_found > 0
    assert result.consequences[0].status == NO_COUNTERMODEL_FOUND_WITHIN_BOUND
    assert result.consequences[0].witness is None


def _force_singleton_axiom(candidate: dict) -> dict:
    altered = copy.deepcopy(candidate)
    altered["axioms"][0]["formula"] = {
        "forall": {
            "variables": ["x"],
            "body": {
                "forall": {
                    "variables": ["y"],
                    "body": {
                        "equals": [
                            {"variable": "x"},
                            {"variable": "y"},
                        ]
                    },
                }
            },
        }
    }
    altered["predicted_consequences"] = []
    return altered


def test_equality_only_language_has_trivial_singleton_model():
    candidate = _force_singleton_axiom(read_candidate("Semigroup"))
    result = search_finite_models(
        candidate,
        min_carrier_size=1,
        max_carrier_size=1,
    )
    assert result.status == FINITE_MODEL_FOUND
    assert result.search_complete is True
    assert result.model_witness is not None
    assert result.model_witness.carrier_size == 1
    assert result.model_witness.as_dict()["nontrivial"] is False


def test_no_model_in_size_two_range_is_not_reported_as_global_inconsistency():
    candidate = _force_singleton_axiom(read_candidate("Semigroup"))
    candidate["predicted_consequences"] = [{
        "id": "CONJ-REFLEXIVE-EQUALITY",
        "label": "Reflexive equality control",
        "statement": {
            "forall": {
                "variables": ["z"],
                "body": {"equals": [{"variable": "z"}, {"variable": "z"}]},
            }
        },
        "status": "conjecture",
        "uses_axioms": ["AX-ASSOC"],
    }]
    result = search_finite_models(
        candidate,
        min_carrier_size=2,
        max_carrier_size=2,
    )
    assert result.status == NO_MODEL_FOUND_WITHIN_BOUND
    assert result.search_complete is True
    assert result.models_found == 0
    assert result.model_witness is None
    assert result.min_carrier_size == result.max_carrier_size == 2
    assert len(result.consequences) == 1
    assert result.consequences[0].status == NO_AXIOM_MODEL_FOUND_WITHIN_BOUND



def test_no_axiom_model_status_is_exported_from_public_umsd_package():
    import umsd

    assert umsd.NO_AXIOM_MODEL_FOUND_WITHIN_BOUND == NO_AXIOM_MODEL_FOUND_WITHIN_BOUND

def test_interpretation_budget_preserves_found_countermodel_but_marks_search_incomplete():
    result = search_finite_models(
        read_candidate("Semigroup"),
        min_carrier_size=2,
        max_carrier_size=2,
        max_interpretations=1,
    )
    assert result.status == FINITE_MODEL_FOUND
    assert result.search_complete is False
    assert result.interpretations_examined == 1
    assert result.consequences[0].status == COUNTERMODEL_FOUND
    assert result.stop_reason == "max_interpretations exhausted"


def test_formula_budget_exhaustion_abstains_instead_of_claiming_no_model():
    result = search_finite_models(
        read_candidate("Semigroup"),
        min_carrier_size=2,
        max_carrier_size=2,
        max_formula_evaluations=1,
    )
    assert result.status == UNRESOLVED_BUDGET
    assert result.search_complete is False
    assert result.model_witness is None
    assert result.consequences[0].status == UNRESOLVED_BUDGET
    assert result.stop_reason == "max_formula_evaluations exhausted"


def test_table_entry_budget_stops_before_constructing_oversized_operation_tables():
    result = search_finite_models(
        read_candidate("Group"),
        min_carrier_size=2,
        max_carrier_size=2,
        max_table_entries_per_interpretation=3,
    )
    assert result.status == UNRESOLVED_BUDGET
    assert result.search_complete is False
    assert result.interpretations_examined == 0
    assert "requires 7 table entries" in result.stop_reason


def test_serialized_result_states_bounded_assurance_boundary():
    result = search_finite_models(
        read_candidate("Monoid"),
        min_carrier_size=2,
        max_carrier_size=2,
    ).as_dict()
    assert result["search_complete"] is True
    assert "not a proof" in result["assurance_boundary"]
    assert result["model_witness"]["nontrivial"] is True
    assert result["consequences"][0]["status"] == NO_COUNTERMODEL_FOUND_WITHIN_BOUND


@pytest.mark.parametrize(
    "kwargs",
    [
        {"min_carrier_size": 0},
        {"max_carrier_size": True},
        {"min_carrier_size": 3, "max_carrier_size": 2},
        {"max_interpretations": 0},
        {"max_formula_evaluations": -1},
        {"max_table_entries_per_interpretation": False},
    ],
)
def test_invalid_budgets_are_rejected(kwargs):
    with pytest.raises(FiniteModelSearchError):
        search_finite_models(read_candidate("Semigroup"), **kwargs)


def test_invalid_candidate_is_rejected_before_model_search():
    candidate = read_candidate("Semigroup")
    candidate["axioms"][0]["formula"]["forall"]["body"]["equals"][0] = {
        "variable": "not_bound"
    }
    with pytest.raises(FiniteModelSearchError, match="candidate validation failed"):
        search_finite_models(candidate)


def test_nontrivial_group_axiom_rejects_singleton_and_finds_two_element_model():
    result = search_finite_models(
        read_candidate("NontrivialGroup"),
        min_carrier_size=1,
        max_carrier_size=2,
    )
    assert result.status == FINITE_MODEL_FOUND
    assert result.search_complete is True
    assert result.model_witness is not None
    assert result.model_witness.carrier_size == 2
    assert result.models_found > 0
    assert result.consequences[0].status == NO_COUNTERMODEL_FOUND_WITHIN_BOUND



def _attach_unverified_proof_metadata(candidate: dict) -> dict:
    consequence = candidate["predicted_consequences"][0]
    consequence["status"] = "proved_theorem"
    consequence["proof"] = {
        "system": "Lean",
        "artifact_ref": "unverified/external-proof-reference",
        "axiom_dependencies": list(consequence["uses_axioms"]),
    }
    return candidate


def test_finite_countermodel_flags_conflict_with_proved_theorem_metadata():
    candidate = _attach_unverified_proof_metadata(read_candidate("Semigroup"))
    result = search_finite_models(
        candidate,
        min_carrier_size=2,
        max_carrier_size=2,
    )
    consequence = result.as_dict()["consequences"][0]
    assert consequence["status"] == COUNTERMODEL_FOUND
    assert consequence["declared_consequence_status"] == "proved_theorem"
    assert consequence["proof_metadata_assessment"] == PROVED_THEOREM_CONFLICT
    assert consequence["countermodel"] is not None
    # The search records a conflict against the encoded candidate axioms and
    # statement; it does not inspect or authenticate the external proof file.


def test_absence_of_bounded_countermodel_does_not_verify_proof_metadata():
    candidate = _attach_unverified_proof_metadata(read_candidate("Monoid"))
    result = search_finite_models(
        candidate,
        min_carrier_size=2,
        max_carrier_size=2,
    )
    consequence = result.as_dict()["consequences"][0]
    assert consequence["status"] == NO_COUNTERMODEL_FOUND_WITHIN_BOUND
    assert consequence["declared_consequence_status"] == "proved_theorem"
    assert consequence["proof_metadata_assessment"] == UNVERIFIED_PROOF_METADATA
    assert consequence["countermodel"] is None



def test_proof_metadata_assessment_constants_are_publicly_exported():
    import umsd

    assert umsd.NO_PROOF_CLAIM == NO_PROOF_CLAIM
    assert umsd.PROVED_THEOREM_CONFLICT == PROVED_THEOREM_CONFLICT
    assert umsd.UNVERIFIED_PROOF_METADATA == UNVERIFIED_PROOF_METADATA
