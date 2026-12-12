"""End-to-end HIDDEN-001 development-pipeline safety controls."""
from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "scripts"))

from run_umsd_hidden001_development_pipeline import run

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
    assert group["selected_axiom_count"] == 4
    assert group["finite_model_status"] == "FINITE_MODEL_FOUND"
    assert group["finite_model_carrier_size"] == 2
    assert group["right_inverse_remains_conjecture_in_candidate_json"] is True
    assert group["right_inverse_proposal_sources"] == [
        "MULTISYMBOL_TERM_FUNCTION_FINGERPRINT",
        "MULTISYMBOL_TERM_PAIR_ENUMERATOR",
    ]
    assert group["right_inverse_bounded_countermodel_status"] == (
        "NO_COUNTERMODEL_FOUND_WITHIN_BOUND"
    )
    assert group["generic_right_inverse_lean_proof_generated"] is True

    group_corpus = json.loads(
        (tmp_path / "GeneratedHidden001GroupCandidate.json").read_text(
            encoding="utf-8"
        )
    )
    group_candidate, = group_corpus["candidates"]
    assert len(group_candidate["axioms"]) == 4
    assert len(group_candidate["predicted_consequences"]) == 1
    assert group_candidate["predicted_consequences"][0]["id"] == "CONJ-RIGHT-INVERSE"
    assert group_candidate["predicted_consequences"][0]["status"] == "conjecture"
    assert set(group_candidate["predicted_consequences"][0]["uses_axioms"]) == {
        item["id"] for item in group_candidate["axioms"]
    }

    assert (tmp_path / "GeneratedHidden001Candidate.lean").is_file()
    assert (tmp_path / "GeneratedHidden001FiniteModel.lean").is_file()
    assert (tmp_path / "GeneratedHidden001GroupCandidate.lean").is_file()
    assert (tmp_path / "GeneratedHidden001GroupFiniteModel.lean").is_file()
    proof = (tmp_path / "GeneratedHidden001RightInverseProof.lean").read_text(
        encoding="utf-8"
    )
    assert "theorem right_inverse_from_group_fields" in proof
    assert "#print axioms right_inverse_from_group_fields" in proof
    assert not any(
        line.lstrip().startswith(("axiom ", "sorry", "admit "))
        for line in proof.splitlines()
    )
    assert (tmp_path / "GeneratedHidden001PipelineReport.json").is_file()
