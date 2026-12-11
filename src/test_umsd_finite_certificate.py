"""Tests for converting bounded search witnesses into Lean certificates."""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path

import pytest

from umsd.finite_models import search_finite_models
from umsd.lean_finite_certificate import (
    FiniteCertificateError,
    generate_finite_countermodel_certificate,
    validate_witness,
)

ROOT = Path(__file__).resolve().parent
FIXTURE = ROOT / "fixtures" / "umsd_generative_candidates_v1.json"
CANDIDATE_ID = "GEN-ALG-SEMIGROUP-REF-001"
CONSEQUENCE_ID = "CONJ-SEMIGROUP-RIGHT-IDENTITY-EXISTS"
POSTHOC_FIXTURE = ROOT / "fixtures" / "umsd_gen_posthoc_square_commutation_v1.json"
POSTHOC_CANDIDATE_ID = "GEN-POSTHOC-SQUARE-COMMUTATION-SEMIGROUP-001"
POSTHOC_CONSEQUENCE_ID = "CONJ-SQUARES-COMMUTE"


def read_candidate():
    corpus = json.loads(FIXTURE.read_text(encoding="utf-8"))
    return next(item for item in corpus["candidates"] if item["candidate_id"] == CANDIDATE_ID)


def write_search_result(path: Path):
    result = search_finite_models(
        read_candidate(),
        min_carrier_size=2,
        max_carrier_size=2,
    ).as_dict()
    path.write_text(json.dumps(result, indent=2, sort_keys=True), encoding="utf-8")
    return result


def test_semigroup_countermodel_is_translated_into_a_kernel_checkable_structure(tmp_path):
    search_path = tmp_path / "semigroup-search.json"
    output_path = tmp_path / "GeneratedFiniteChecks.lean"
    result = write_search_result(search_path)

    source = generate_finite_countermodel_certificate(
        FIXTURE,
        search_path,
        candidate_id=CANDIDATE_ID,
        consequence_id=CONSEQUENCE_ID,
        output_path=output_path,
    )

    assert result["consequences"][0]["status"] == "COUNTERMODEL_FOUND"
    assert source == output_path.read_text(encoding="utf-8")
    assert "import UmsdLean.GeneratedCandidates" in source
    assert "structure CandidateStructure" not in source
    assert "model_axiom_AX_ASSOC_" in source
    assert "finite_model_GEN_ALG_SEMIGROUP_REF_001_" in source
    assert "sym_mul_" in source
    assert "finite_countermodel_CONJ_SEMIGROUP_RIGHT_IDENTITY_EXISTS_" in source
    assert "¬ (UMSDGen.Candidate_" in source
    assert "change ¬ ((∃ " in source
    assert "decide" in source
    assert "#print axioms" in source
    assert "Candidate corpus SHA-256:" in source
    assert "Finite-search result SHA-256:" in source
    assert "Proof-metadata assessment: NO_PROOF_CLAIM." in source
    assert ':= "NO_PROOF_CLAIM"' in source
    assert not any(line.lstrip().startswith(("axiom ", "sorry", "admit ")) for line in source.splitlines())


def test_witness_validator_checks_every_operation_table_entry_and_value_range():
    candidate = read_candidate()
    result = search_finite_models(candidate, min_carrier_size=2, max_carrier_size=2).as_dict()
    witness = result["consequences"][0]["countermodel"]
    size, parsed = validate_witness(candidate, witness, min_carrier_size=2, max_carrier_size=2)
    assert size == 2
    assert parsed["mul"]["values"] == [0, 0, 0, 0]


def test_witness_with_missing_table_row_is_rejected():
    candidate = read_candidate()
    result = search_finite_models(candidate, min_carrier_size=2, max_carrier_size=2).as_dict()
    witness = copy.deepcopy(result["consequences"][0]["countermodel"])
    witness["symbols"][0]["table"].pop()
    with pytest.raises(FiniteCertificateError, match="exactly 4 rows"):
        validate_witness(candidate, witness)


def test_witness_with_reordered_or_duplicate_argument_rows_is_rejected():
    candidate = read_candidate()
    result = search_finite_models(candidate, min_carrier_size=2, max_carrier_size=2).as_dict()
    witness = copy.deepcopy(result["consequences"][0]["countermodel"])
    witness["symbols"][0]["table"][1]["arguments"] = [0, 0]
    with pytest.raises(FiniteCertificateError, match="canonical order"):
        validate_witness(candidate, witness)


def test_witness_with_out_of_range_output_is_rejected():
    candidate = read_candidate()
    result = search_finite_models(candidate, min_carrier_size=2, max_carrier_size=2).as_dict()
    witness = copy.deepcopy(result["consequences"][0]["countermodel"])
    witness["symbols"][0]["table"][0]["value"] = 2
    with pytest.raises(FiniteCertificateError, match="must be >= 0 and <= 1"):
        validate_witness(candidate, witness)


def test_witness_cannot_change_symbol_identity_kind_or_arity():
    candidate = read_candidate()
    result = search_finite_models(candidate, min_carrier_size=2, max_carrier_size=2).as_dict()
    witness = copy.deepcopy(result["consequences"][0]["countermodel"])
    witness["symbols"][0]["symbol_id"] = "other_operation"
    with pytest.raises(FiniteCertificateError, match="does not match the candidate signature"):
        validate_witness(candidate, witness)
    witness = copy.deepcopy(result["consequences"][0]["countermodel"])
    witness["symbols"][0]["arity"] = True
    with pytest.raises(FiniteCertificateError, match="must be an integer"):
        validate_witness(candidate, witness)


def test_certificate_refuses_wrong_candidate_or_non_countermodel_result(tmp_path):
    search_path = tmp_path / "search.json"
    result = write_search_result(search_path)
    with pytest.raises(FiniteCertificateError, match="does not match the selected candidate"):
        generate_finite_countermodel_certificate(
            FIXTURE, search_path, candidate_id="GEN-ALG-GROUP-REF-001",
            consequence_id=CONSEQUENCE_ID, output_path=tmp_path / "out.lean",
        )

    result["consequences"][0]["status"] = "NO_COUNTERMODEL_FOUND_WITHIN_BOUND"
    search_path.write_text(json.dumps(result), encoding="utf-8")
    with pytest.raises(FiniteCertificateError, match="must equal COUNTERMODEL_FOUND"):
        generate_finite_countermodel_certificate(
            FIXTURE, search_path, candidate_id=CANDIDATE_ID,
            consequence_id=CONSEQUENCE_ID, output_path=tmp_path / "out.lean",
        )


def test_certificate_rejects_countermodel_outside_recorded_search_range(tmp_path):
    search_path = tmp_path / "search.json"
    result = write_search_result(search_path)
    result["consequences"][0]["countermodel"]["carrier_size"] = 3
    result["consequences"][0]["countermodel"]["carrier"] = [0, 1, 2]
    result["consequences"][0]["countermodel"]["symbols"][0]["table"] = [
        {"arguments": [a, b], "value": 0}
        for a in range(3) for b in range(3)
    ]
    search_path.write_text(json.dumps(result), encoding="utf-8")
    with pytest.raises(FiniteCertificateError, match="above the declared search upper bound"):
        generate_finite_countermodel_certificate(
            FIXTURE, search_path, candidate_id=CANDIDATE_ID,
            consequence_id=CONSEQUENCE_ID, output_path=tmp_path / "out.lean",
        )


def test_certificate_hashes_exact_candidate_and_search_artifact_bytes(tmp_path):
    search_path = tmp_path / "search.json"
    write_search_result(search_path)
    output_path = tmp_path / "certificate.lean"
    source = generate_finite_countermodel_certificate(
        FIXTURE, search_path, candidate_id=CANDIDATE_ID,
        consequence_id=CONSEQUENCE_ID, output_path=output_path,
    )
    import hashlib

    assert hashlib.sha256(FIXTURE.read_bytes()).hexdigest() in source
    assert hashlib.sha256(search_path.read_bytes()).hexdigest() in source


def test_certificate_renderer_fails_closed_for_metadata_only_map_declarations(tmp_path):
    search_path = tmp_path / "search.json"
    result = write_search_result(search_path)
    # A model witness cannot be silently certified when the candidate also
    # declares maps that the current generated structure representation omits.
    candidate = read_candidate()
    candidate["maps"] = [{
        "id": "MAP1", "kind": "homomorphism",
        "source_candidate_id": candidate["candidate_id"],
        "target_candidate_id": candidate["candidate_id"],
        "carrier_map_symbol": "f", "preserves_operations": [],
    }]
    corpus = json.loads(FIXTURE.read_text(encoding="utf-8"))
    corpus["candidates"] = [
        candidate if item["candidate_id"] == CANDIDATE_ID else item
        for item in corpus["candidates"]
    ]
    altered_corpus = tmp_path / "altered-corpus.json"
    altered_corpus.write_text(json.dumps(corpus), encoding="utf-8")
    with pytest.raises(FiniteCertificateError, match="maps is not supported"):
        generate_finite_countermodel_certificate(
            altered_corpus, search_path, candidate_id=CANDIDATE_ID,
            consequence_id=CONSEQUENCE_ID, output_path=tmp_path / "out.lean",
        )



def test_certificate_records_conflict_when_countermodel_falsifies_proved_theorem_metadata(tmp_path):
    corpus = json.loads(FIXTURE.read_text(encoding="utf-8"))
    candidate = next(item for item in corpus["candidates"] if item["candidate_id"] == CANDIDATE_ID)
    consequence = next(item for item in candidate["predicted_consequences"] if item["id"] == CONSEQUENCE_ID)
    consequence["status"] = "proved_theorem"
    consequence["proof"] = {
        "system": "Lean",
        "artifact_ref": "unverified/external-proof-reference",
        "axiom_dependencies": list(consequence["uses_axioms"]),
    }
    altered_corpus = tmp_path / "proved-theorem-metadata-corpus.json"
    altered_corpus.write_text(json.dumps(corpus, indent=2), encoding="utf-8")

    from umsd.finite_models import search_finite_models

    search_result = search_finite_models(
        candidate,
        min_carrier_size=2,
        max_carrier_size=2,
    ).as_dict()
    assert search_result["consequences"][0]["proof_metadata_assessment"] == "PROVED_THEOREM_CONFLICT"
    search_path = tmp_path / "proved-theorem-search.json"
    search_path.write_text(json.dumps(search_result, indent=2, sort_keys=True), encoding="utf-8")

    source = generate_finite_countermodel_certificate(
        altered_corpus,
        search_path,
        candidate_id=CANDIDATE_ID,
        consequence_id=CONSEQUENCE_ID,
        output_path=tmp_path / "proved-theorem-conflict.lean",
    )
    assert "Candidate declaration status: proved_theorem." in source
    assert "Proof-metadata assessment: PROVED_THEOREM_CONFLICT." in source
    assert ':= "PROVED_THEOREM_CONFLICT"' in source
    assert "External proof-artifact references are metadata and are not imported or authenticated." in source
    assert "A metadata conflict is scoped to the encoded candidate axioms and proposition." in source


def test_certificate_rejects_proof_metadata_assessment_that_disagrees_with_candidate(tmp_path):
    search_path = tmp_path / "search.json"
    result = write_search_result(search_path)
    result["consequences"][0]["proof_metadata_assessment"] = "PROVED_THEOREM_CONFLICT"
    search_path.write_text(json.dumps(result), encoding="utf-8")
    with pytest.raises(FiniteCertificateError, match="does not match the verified witness and candidate metadata"):
        generate_finite_countermodel_certificate(
            FIXTURE,
            search_path,
            candidate_id=CANDIDATE_ID,
            consequence_id=CONSEQUENCE_ID,
            output_path=tmp_path / "out.lean",
        )


def test_posthoc_square_commutation_certificate_imports_its_separate_candidate_module(tmp_path):
    corpus = json.loads(POSTHOC_FIXTURE.read_text(encoding="utf-8"))
    candidate, = corpus["candidates"]
    search_path = tmp_path / "posthoc-square-search.json"
    output_path = tmp_path / "GeneratedPosthocSquareChecks.lean"
    result = search_finite_models(
        candidate,
        min_carrier_size=2,
        max_carrier_size=2,
    ).as_dict()
    search_path.write_text(json.dumps(result, indent=2, sort_keys=True), encoding="utf-8")

    source = generate_finite_countermodel_certificate(
        POSTHOC_FIXTURE,
        search_path,
        candidate_id=POSTHOC_CANDIDATE_ID,
        consequence_id=POSTHOC_CONSEQUENCE_ID,
        output_path=output_path,
        candidate_module="UmsdLean.GeneratedPosthocSquareCandidate",
    )

    assert result["search_complete"] is True
    assert result["consequences"][0]["status"] == "COUNTERMODEL_FOUND"
    assert source.startswith("import UmsdLean.GeneratedPosthocSquareCandidate")
    assert "model_axiom_AX_ASSOC_" in source
    assert "finite_countermodel_CONJ_SQUARES_COMMUTE_" in source
    assert source == output_path.read_text(encoding="utf-8")


def test_certificate_rejects_unsafe_candidate_module_path(tmp_path):
    search_path = tmp_path / "semigroup-search.json"
    write_search_result(search_path)
    with pytest.raises(FiniteCertificateError, match="candidate_module"):
        generate_finite_countermodel_certificate(
            FIXTURE,
            search_path,
            candidate_id=CANDIDATE_ID,
            consequence_id=CONSEQUENCE_ID,
            output_path=tmp_path / "Unsafe.lean",
            candidate_module="../Unsafe",
        )



def test_separate_candidate_certificates_use_disjoint_lean_namespaces(tmp_path):
    # Both candidate corpora deliberately reuse operation ID "mul" and axiom
    # ID "AX-ASSOC". Their modules must not generate the same Lean declaration
    # names, including the implementation details generated by decide.
    semigroup_search = tmp_path / "semigroup-search.json"
    write_search_result(semigroup_search)
    semigroup_source = generate_finite_countermodel_certificate(
        FIXTURE,
        semigroup_search,
        candidate_id=CANDIDATE_ID,
        consequence_id=CONSEQUENCE_ID,
        output_path=tmp_path / "GeneratedFiniteChecks.lean",
    )

    posthoc_corpus = json.loads(POSTHOC_FIXTURE.read_text(encoding="utf-8"))
    posthoc_candidate, = posthoc_corpus["candidates"]
    posthoc_result = search_finite_models(
        posthoc_candidate,
        min_carrier_size=2,
        max_carrier_size=2,
    ).as_dict()
    posthoc_search = tmp_path / "posthoc-search.json"
    posthoc_search.write_text(json.dumps(posthoc_result, indent=2, sort_keys=True), encoding="utf-8")
    posthoc_source = generate_finite_countermodel_certificate(
        POSTHOC_FIXTURE,
        posthoc_search,
        candidate_id=POSTHOC_CANDIDATE_ID,
        consequence_id=POSTHOC_CONSEQUENCE_ID,
        output_path=tmp_path / "GeneratedPosthocSquareChecks.lean",
        candidate_module="UmsdLean.GeneratedPosthocSquareCandidate",
    )

    namespace_pattern = r"(?m)^namespace (UMSDGenFiniteCertificates\.Certificate_[A-Fa-f0-9]{64})$"
    semigroup_namespaces = re.findall(namespace_pattern, semigroup_source)
    posthoc_namespaces = re.findall(namespace_pattern, posthoc_source)
    assert len(semigroup_namespaces) == len(posthoc_namespaces) == 1
    assert semigroup_namespaces[0] != posthoc_namespaces[0]
    assert semigroup_source.count("end " + semigroup_namespaces[0]) == 1
    assert posthoc_source.count("end " + posthoc_namespaces[0]) == 1
    assert "model_symbol_mul_" in semigroup_source
    assert "model_symbol_mul_" in posthoc_source
    assert "model_axiom_AX_ASSOC_" in semigroup_source
    assert "model_axiom_AX_ASSOC_" in posthoc_source
