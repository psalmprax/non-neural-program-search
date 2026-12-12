"""End-to-end HIDDEN-001 development-pipeline safety controls."""
from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "scripts"))

from run_umsd_hidden001_development_pipeline import run
TRAINING = ROOT / "fixtures" / "umsd_gen_hidden_001_training_v0.json"


def test_pipeline_constructs_explicit_candidate_and_nontrivial_model_without_eval_data(tmp_path):
    report = run(TRAINING, tmp_path)
    assert report["status"] == "DEVELOPMENT_INTEGRATION_CONTROL_COMPLETE"
    assert report["candidate_status"] == "PROPOSED_CANDIDATE"
    assert report["finite_model_status"] == "FINITE_MODEL_FOUND"
    assert report["finite_model_carrier_size"] == 2
    assert report["evaluation_artifact_loaded"] is False
    assert report["proposal_sources"] == [
        "MULTISYMBOL_TERM_FUNCTION_FINGERPRINT",
        "MULTISYMBOL_TERM_PAIR_ENUMERATOR",
    ]
    assert (tmp_path / "GeneratedHidden001Candidate.lean").is_file()
    assert (tmp_path / "GeneratedHidden001FiniteModel.lean").is_file()
    assert (tmp_path / "GeneratedHidden001PipelineReport.json").is_file()
