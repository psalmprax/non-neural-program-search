"""Controls for positive finite-model Lean certificates."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from umsd.finite_models import search_finite_models
from umsd.lean_finite_model_certificate import (
    FiniteModelCertificateError,
    generate_finite_model_certificate,
)

ROOT = Path(__file__).resolve().parent
FIXTURE = ROOT / "fixtures" / "umsd_generative_candidates_v1.json"


def _semigroup():
    corpus = json.loads(FIXTURE.read_text(encoding="utf-8"))
    return corpus, next(
        item for item in corpus["candidates"]
        if item["candidate_id"] == "GEN-ALG-SEMIGROUP-REF-001"
    )


def test_positive_finite_model_certificate_proves_nonempty_candidate_model(tmp_path):
    corpus, candidate = _semigroup()
    result = search_finite_models(candidate, min_carrier_size=2, max_carrier_size=2)
    assert result.status == "FINITE_MODEL_FOUND"
    corpus_path = tmp_path / "candidate.json"
    search_path = tmp_path / "search.json"
    output_path = tmp_path / "PositiveFiniteModel.lean"
    corpus_path.write_text(json.dumps(corpus, indent=2), encoding="utf-8")
    search_path.write_text(json.dumps(result.as_dict(), indent=2, sort_keys=True), encoding="utf-8")
    source = generate_finite_model_certificate(
        corpus_path,
        search_path,
        candidate_id=candidate["candidate_id"],
        output_path=output_path,
        candidate_module="UmsdLean.GeneratedCandidates",
    )
    assert source.startswith("import UmsdLean.GeneratedCandidates")
    assert "theorem finite_model_exists_" in source
    assert "theorem model_axiom_AX_ASSOC_" in source
    assert "Nonempty (UMSDGen." in source
    assert "decide" in source
    assert "sorry" not in source
    assert output_path.read_text(encoding="utf-8") == source


def test_certificate_accepts_a_valid_witness_even_when_search_was_incomplete(tmp_path):
    corpus, candidate = _semigroup()
    result = search_finite_models(
        candidate,
        min_carrier_size=2,
        max_carrier_size=2,
        max_interpretations=1,
    )
    assert result.status == "FINITE_MODEL_FOUND"
    assert result.search_complete is False
    corpus_path = tmp_path / "candidate.json"
    search_path = tmp_path / "search.json"
    corpus_path.write_text(json.dumps(corpus, indent=2), encoding="utf-8")
    search_path.write_text(json.dumps(result.as_dict(), indent=2, sort_keys=True), encoding="utf-8")
    source = generate_finite_model_certificate(
        corpus_path,
        search_path,
        candidate_id=candidate["candidate_id"],
        output_path=tmp_path / "IncompleteSearchModel.lean",
    )
    assert "Finite-model search complete in requested bounds: false" in source
    assert "theorem finite_model_exists_" in source


def test_certificate_rejects_a_mismatched_candidate_and_tampered_witness(tmp_path):
    corpus, candidate = _semigroup()
    result = search_finite_models(candidate, min_carrier_size=2, max_carrier_size=2).as_dict()
    corpus_path = tmp_path / "candidate.json"
    search_path = tmp_path / "search.json"
    corpus_path.write_text(json.dumps(corpus, indent=2), encoding="utf-8")
    search_path.write_text(json.dumps(result, indent=2, sort_keys=True), encoding="utf-8")
    with pytest.raises(FiniteModelCertificateError, match="exactly one candidate"):
        generate_finite_model_certificate(
            corpus_path,
            tmp_path / "not-created.json",
            candidate_id="SOME-OTHER-CANDIDATE",
            output_path=tmp_path / "WrongCandidate.lean",
        )

    result["model_witness"]["symbols"][0]["table"][0]["value"] = 1
    search_path.write_text(json.dumps(result, indent=2, sort_keys=True), encoding="utf-8")
    with pytest.raises(FiniteModelCertificateError, match="does not satisfy candidate axiom"):
        generate_finite_model_certificate(
            corpus_path,
            search_path,
            candidate_id=candidate["candidate_id"],
            output_path=tmp_path / "Tampered.lean",
        )
