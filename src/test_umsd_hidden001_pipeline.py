"""End-to-end HIDDEN-001 development-pipeline safety controls."""
from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "scripts"))

from run_umsd_hidden001_development_pipeline import run
from run_umsd_hidden001_axiom_minimality import run as run_minimality

TRAINING = ROOT / "fixtures" / "umsd_gen_hidden_001_training_v0.json"


def test_pipeline_constructs_explicit_candidate_and_nontrivial_model_without_eval_data(tmp_path):
    report = run(TRAINING, tmp_path)
    assert report["status"] == "DEVELOPMENT_INTEGRATION_CONTROL_COMPLETE"
    assert report["evaluation_artifact_loaded"] is False

    associativity = report["associativity_control"]
    assert associativity["candidate_status"] == "PROPOSED_CANDIDATE"
    assert associativity["finite_model_status"] == "FINITE_MODEL_FOUND"
    assert associativity["finite_model_carrier_size"] == 2

    group = report["group_reference_control"]
    assert group["candidate_status"] == "PROPOSED_CANDIDATE"
    assert group["selected_axiom_count"] == 3
    assert group["finite_model_status"] == "FINITE_MODEL_FOUND"
    assert group["finite_model_carrier_size"] == 2
    assert group["right_identity_remains_conjecture_in_candidate_json"] is True
    assert group["right_identity_proposal_sources"] == [
        "MULTISYMBOL_TERM_FUNCTION_FINGERPRINT",
        "MULTISYMBOL_TERM_PAIR_ENUMERATOR",
    ]
    assert group["right_inverse_remains_conjecture_in_candidate_json"] is True
    assert group["right_inverse_proposal_sources"] == [
        "MULTISYMBOL_TERM_FUNCTION_FINGERPRINT",
        "MULTISYMBOL_TERM_PAIR_ENUMERATOR",
    ]
    assert group["right_identity_bounded_countermodel_status"] == (
        "NO_COUNTERMODEL_FOUND_WITHIN_BOUND"
    )
    assert group["right_inverse_bounded_countermodel_status"] == (
        "NO_COUNTERMODEL_FOUND_WITHIN_BOUND"
    )
    assert group["generic_right_identity_lean_proof_generated"] is True
    assert group["generic_right_inverse_lean_proof_generated"] is True
    assert group["axiom_count_reduction_from_four_law_reference"] == 1

    group_corpus = json.loads(
        (tmp_path / "GeneratedHidden001GroupCandidate.json").read_text(
            encoding="utf-8"
        )
    )
    group_candidate, = group_corpus["candidates"]
    assert len(group_candidate["axioms"]) == 3
    assert {item["id"] for item in group_candidate["predicted_consequences"]} == {
        "CONJ-RIGHT-IDENTITY", "CONJ-RIGHT-INVERSE"
    }
    assert all(item["status"] == "conjecture" for item in group_candidate["predicted_consequences"])
    assert all(
        set(item["uses_axioms"]) == {axiom["id"] for axiom in group_candidate["axioms"]}
        for item in group_candidate["predicted_consequences"]
    )

    assert (tmp_path / "GeneratedHidden001Candidate.lean").is_file()
    assert (tmp_path / "GeneratedHidden001FiniteModel.lean").is_file()
    assert (tmp_path / "GeneratedHidden001GroupCandidate.lean").is_file()
    assert (tmp_path / "GeneratedHidden001GroupFiniteModel.lean").is_file()
    right_identity_proof = (tmp_path / "GeneratedHidden001RightIdentityProof.lean").read_text(
        encoding="utf-8"
    )
    assert "theorem right_identity_from_group_fields" in right_identity_proof
    assert "#print axioms right_identity_from_group_fields" in right_identity_proof
    right_inverse_proof = (tmp_path / "GeneratedHidden001RightInverseProof.lean").read_text(
        encoding="utf-8"
    )
    assert "theorem right_inverse_from_group_fields" in right_inverse_proof
    assert "#print axioms right_inverse_from_group_fields" in right_inverse_proof
    for proof in (right_identity_proof, right_inverse_proof):
        assert not any(
            line.lstrip().startswith(("axiom ", "sorry", "admit "))
            for line in proof.splitlines()
        )
    assert (tmp_path / "GeneratedHidden001AxiomAblationReport.json").is_file()
    assert (tmp_path / "GeneratedHidden001AblateAssociativityCountermodel.lean").is_file()
    assert (tmp_path / "GeneratedHidden001AblateLeftIdentityCountermodel.lean").is_file()
    assert (tmp_path / "GeneratedHidden001AblateLeftInverseCountermodel.lean").is_file()
    assert (tmp_path / "GeneratedHidden001PipelineReport.json").is_file()

    minimality = run_minimality(
        tmp_path / "GeneratedHidden001GroupCandidate.json",
        tmp_path,
    )
    assert minimality["status"] == "THREE_LAW_ABLATION_CONTROLS_COMPLETE"
    assert minimality["base_axiom_count"] == 3
    assert set(minimality["ablation_results"]) == {
        "associativity", "left_identity", "left_inverse"
    }
    assert all(
        item["finite_model_status"] == "FINITE_MODEL_FOUND"
        and item["search_complete"] is True
        and item["countermodel_status"] == "COUNTERMODEL_FOUND"
        and item["countermodel_carrier_size"] == 2
        for item in minimality["ablation_results"].values()
    )
