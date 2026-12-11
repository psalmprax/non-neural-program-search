"""Representation controls for UMSD-GEN-001 candidate packages.

These tests establish parser/schema behaviour only. They do not prove the
reference structures, candidate consistency, theorem validity, or novelty.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from umsd.generative_schema import (
    CandidateValidationError,
    load_candidate_corpus,
    validate_candidate_document,
)

ROOT = Path(__file__).resolve().parent
FIXTURE = ROOT / "fixtures" / "umsd_generative_candidates_v1.json"
SCHEMA = ROOT.parent / "schemas" / "umsd_gen_candidate_v1.schema.json"


def read_corpus():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def by_name(corpus, name):
    return next(item for item in corpus["candidates"] if item["definition"]["name"] == name)


def test_reference_corpus_contains_semigroup_monoid_group_and_nontrivial_group_controls():
    summaries = load_candidate_corpus(FIXTURE)
    assert [item["definition_name"] for item in summaries] == ["Semigroup", "Monoid", "Group", "NontrivialGroup"]
    assert [item["axiom_count"] for item in summaries] == [1, 3, 5, 6]
    assert [item["predicted_consequence_count"] for item in summaries] == [1, 1, 1, 1]
    assert all(item["candidate_status"] == "KNOWN_REFERENCE_CONTROL" for item in summaries)



def test_semigroup_false_near_miss_is_recorded_as_a_conjecture_not_an_axiom():
    semigroup = by_name(read_corpus(), "Semigroup")
    consequence = semigroup["predicted_consequences"][0]
    assert consequence["id"] == "CONJ-SEMIGROUP-RIGHT-IDENTITY-EXISTS"
    assert consequence["status"] == "conjecture"
    assert consequence["uses_axioms"] == ["AX-ASSOC"]
    assert all(item["kind"] == "axiom" for item in semigroup["axioms"])

def test_schema_document_is_valid_json_and_declares_recursive_logic_grammar():
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert schema["properties"]["schema_version"]["const"] == "1.1.0"
    assert {"term", "formula", "axiom", "consequence", "provenance"} <= set(schema["$defs"])
    assert "not" in [next(iter(item["properties"])) for item in schema["$defs"]["formula"]["oneOf"]]


def test_axiom_and_consequence_roles_are_separate_and_consequences_list_only_axiom_dependencies():
    group = by_name(read_corpus(), "Group")
    assert all(item["kind"] == "axiom" for item in group["axioms"])
    assert group["predicted_consequences"][0]["status"] == "conjecture"
    assert set(group["predicted_consequences"][0]["uses_axioms"]) <= {
        item["id"] for item in group["axioms"]
    }
    assert "proof" not in group["predicted_consequences"][0]
    monoid = by_name(read_corpus(), "Monoid")
    assert monoid["predicted_consequences"][0]["uses_axioms"] == ["AX-RIGHT-UNIT"]


def test_unbound_variables_are_rejected():
    group = by_name(read_corpus(), "Group")
    malformed = copy.deepcopy(group)
    malformed["axioms"][0]["formula"]["forall"]["body"]["equals"][0] = {"variable": "not_bound"}
    with pytest.raises(CandidateValidationError, match="unbound variable"):
        validate_candidate_document(malformed)


def test_unknown_symbols_and_wrong_function_arities_are_rejected():
    group = by_name(read_corpus(), "Group")
    unknown_symbol = copy.deepcopy(group)
    unknown_symbol["axioms"][0]["formula"]["forall"]["body"]["equals"][0]["apply"]["symbol"] = "multiply_unknown"
    with pytest.raises(CandidateValidationError, match="not a declared function"):
        validate_candidate_document(unknown_symbol)
    wrong_arity = copy.deepcopy(group)
    wrong_arity["axioms"][0]["formula"]["forall"]["body"]["equals"][0]["apply"]["arguments"] = [{"variable": "x"}]
    with pytest.raises(CandidateValidationError, match="expected 2 arguments"):
        validate_candidate_document(wrong_arity)


def test_consequence_cannot_be_promoted_to_axiom_or_claim_proof_without_artifact():
    group = by_name(read_corpus(), "Group")
    invalid_role = copy.deepcopy(group)
    invalid_role["axioms"][0]["kind"] = "theorem"
    with pytest.raises(CandidateValidationError, match="must be axiom"):
        validate_candidate_document(invalid_role)
    unsupported_proof_claim = copy.deepcopy(group)
    unsupported_proof_claim["predicted_consequences"][0]["status"] = "proved_theorem"
    with pytest.raises(CandidateValidationError, match="requires proof-system and artifact evidence"):
        validate_candidate_document(unsupported_proof_claim)


def test_consequence_cannot_reference_an_undeclared_or_consequence_as_axiom():
    group = by_name(read_corpus(), "Group")
    malformed = copy.deepcopy(group)
    malformed["predicted_consequences"][0]["uses_axioms"] = ["CONJ-LEFT-CANCEL"]
    with pytest.raises(CandidateValidationError, match="declared axiom IDs only"):
        validate_candidate_document(malformed)


def test_homomorphism_and_isomorphism_records_must_reference_declared_maps():
    group = by_name(read_corpus(), "Group")
    malformed = copy.deepcopy(group)
    malformed["equivalences"] = [{"id": "ISO-SELF", "kind": "isomorphism", "forward_map_id": "MISSING-FORWARD", "inverse_map_id": "MISSING-INVERSE"}]
    with pytest.raises(CandidateValidationError, match="must reference a declared map"):
        validate_candidate_document(malformed)


def test_well_formed_map_and_equivalence_declarations_are_accepted_as_declarations_only(tmp_path):
    group = by_name(read_corpus(), "Group")
    candidate = copy.deepcopy(group)
    candidate["maps"] = [
        {"id": "MAP-ID", "kind": "homomorphism", "source_candidate_id": candidate["candidate_id"],
         "target_candidate_id": candidate["candidate_id"], "carrier_map_symbol": "identity_map",
         "preserves_operations": [{"source_symbol_id": "mul", "target_symbol_id": "mul"}]},
        {"id": "MAP-INVERSE", "kind": "homomorphism", "source_candidate_id": candidate["candidate_id"],
         "target_candidate_id": candidate["candidate_id"], "carrier_map_symbol": "identity_map_inverse",
         "preserves_operations": [{"source_symbol_id": "mul", "target_symbol_id": "mul"}]},
    ]
    candidate["equivalences"] = [{"id": "ISO-SELF", "kind": "isomorphism", "forward_map_id": "MAP-ID", "inverse_map_id": "MAP-INVERSE"}]
    assert validate_candidate_document(candidate)["definition_name"] == "Group"
    corpus = read_corpus()
    corpus["candidates"] = [candidate]
    path = tmp_path / "candidate_map_test.json"
    path.write_text(json.dumps(corpus), encoding="utf-8")
    assert len(load_candidate_corpus(path)) == 1


def test_duplicate_json_keys_and_floating_point_numbers_fail_closed(tmp_path):
    for name, payload, message in [
        ("duplicate", '{"corpus_id":"a","corpus_id":"b"}', "duplicate object key"),
        ("floating", '{"corpus_id":"a","x":0.5}', "floating-point number"),
        ("nonstandard", '{"corpus_id":"a","x":NaN}', "non-standard JSON constant"),
    ]:
        path = tmp_path / f"{name}.json"
        path.write_text(payload, encoding="utf-8")
        with pytest.raises(CandidateValidationError, match=message):
            load_candidate_corpus(path)


def test_map_endpoints_and_preserved_operations_must_resolve_within_the_corpus(tmp_path):
    corpus = read_corpus()
    group = by_name(corpus, "Group")
    group["maps"] = [{"id": "MAP-1", "kind": "homomorphism", "source_candidate_id": "MISSING",
      "target_candidate_id": group["candidate_id"], "carrier_map_symbol": "f",
      "preserves_operations": [{"source_symbol_id": "mul", "target_symbol_id": "mul"}]}]
    path = tmp_path / "dangling_map.json"
    path.write_text(json.dumps(corpus), encoding="utf-8")
    with pytest.raises(CandidateValidationError, match="must both exist in this corpus"):
        load_candidate_corpus(path)
    group["maps"][0]["source_candidate_id"] = group["candidate_id"]
    group["maps"][0]["preserves_operations"][0]["source_symbol_id"] = "missing_operation"
    path.write_text(json.dumps(corpus), encoding="utf-8")
    with pytest.raises(CandidateValidationError, match="unknown source operation"):
        load_candidate_corpus(path)


def test_unhashable_enum_values_and_non_finite_budgets_fail_with_validation_errors():
    group = by_name(read_corpus(), "Group")
    malformed_status = copy.deepcopy(group)
    malformed_status["candidate_status"] = []
    with pytest.raises(CandidateValidationError, match="candidate_status"):
        validate_candidate_document(malformed_status)
    malformed_symbol = copy.deepcopy(group)
    malformed_symbol["signature"]["symbols"][0]["kind"] = []
    with pytest.raises(CandidateValidationError, match="must be one of"):
        validate_candidate_document(malformed_symbol)
    malformed_budget = copy.deepcopy(group)
    malformed_budget["provenance"]["compute_budget"]["limit"] = float("nan")
    with pytest.raises(CandidateValidationError, match="finite non-negative"):
        validate_candidate_document(malformed_budget)


def test_duplicate_candidate_ids_are_rejected(tmp_path):
    corpus = read_corpus()
    corpus["candidates"].append(copy.deepcopy(corpus["candidates"][0]))
    path = tmp_path / "duplicate_candidates.json"
    path.write_text(json.dumps(corpus), encoding="utf-8")
    with pytest.raises(CandidateValidationError, match="candidate IDs must be unique"):
        load_candidate_corpus(path)


def test_negation_can_express_nontriviality_and_rejects_unbound_variables():
    nontrivial_group = by_name(read_corpus(), "NontrivialGroup")
    axiom = next(item for item in nontrivial_group["axioms"] if item["id"] == "AX-NONTRIVIAL")
    assert axiom["formula"] == {
        "exists": {
            "variables": ["x"],
            "body": {"not": {"equals": [{"variable": "x"}, {"constant": "one"}]}},
        }
    }
    assert validate_candidate_document(nontrivial_group)["axiom_count"] == 6

    malformed = copy.deepcopy(nontrivial_group)
    axiom = next(item for item in malformed["axioms"] if item["id"] == "AX-NONTRIVIAL")
    axiom["formula"]["exists"]["body"]["not"]["equals"][0] = {"variable": "unbound"}
    with pytest.raises(CandidateValidationError, match="unbound variable"):
        validate_candidate_document(malformed)
