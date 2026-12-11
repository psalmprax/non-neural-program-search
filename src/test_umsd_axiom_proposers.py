"""Controls for the two bounded UMSD-GEN equational proposers."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from umsd.axiom_proposers import (
    AxiomProposerError,
    FINGERPRINT,
    PAIRWISE,
    _json_to_term,
    load_observation_corpus,
    propose_fingerprints,
    propose_pairwise,
    run_proposer_comparison,
    validate_observation_corpus,
)
from umsd.finite_models import COUNTERMODEL_FOUND, search_finite_models

ROOT = Path(__file__).resolve().parent
FIXTURE = ROOT / "fixtures" / "umsd_gen_axiom_observations_v1.json"
SCHEMA = ROOT.parent / "schemas" / "umsd_gen_observations_v1.schema.json"


def _read_document():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def _formula_identity_key(formula):
    return json.dumps(formula, sort_keys=True, separators=(",", ":"))


def _is_associativity(formula):
    if set(formula) != {"forall"}:
        return False
    quantified = formula["forall"]
    if set(quantified["variables"]) != {"x", "y", "z"}:
        return False
    body = quantified["body"]
    if set(body) != {"equals"}:
        return False
    left, right = [
        _json_to_term(item, "mul") for item in body["equals"]
    ]

    def pattern(a, b):
        return (
            a[0] == "o" and a[1][0] == "o"
            and b[0] == "o" and b[2][0] == "o"
            and a[1][1] == b[1]
            and a[1][2] == b[2][1]
            and a[2] == b[2][2]
        )

    return pattern(left, right) or pattern(right, left)


def _is_commutativity(formula):
    if set(formula) != {"forall"}:
        return False
    quantified = formula["forall"]
    if len(quantified["variables"]) != 2:
        return False
    left, right = [
        _json_to_term(item, "mul")
        for item in quantified["body"]["equals"]
    ]
    return (
        left[0] == right[0] == "o"
        and left[1] == right[2]
        and left[2] == right[1]
        and left[1][0] == left[2][0] == "v"
    )


def test_frozen_corpus_has_two_training_and_two_heldout_algebras():
    corpus, digest = load_observation_corpus(FIXTURE)
    assert len(digest) == 64
    assert corpus["training_ids"] == ["TRAIN-C2-ADD", "TRAIN-S3-COMPOSITION"]
    assert corpus["heldout_ids"] == ["HELDOUT-C3-ADD", "HELDOUT-C3-SUBTRACTION"]
    assert corpus["operation_id"] == "mul"
    assert corpus["examples"][1]["carrier_size"] == 6


def test_observation_schema_is_draft_2020_12_and_matches_fixture_shape():
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    document = _read_document()
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert schema["properties"]["schema_version"]["const"] == "1.0.0"
    assert set(document) == set(schema["required"])


def test_pairwise_enumerator_proposes_associativity_but_not_commutativity():
    corpus, digest = load_observation_corpus(FIXTURE)
    result = propose_pairwise(corpus)
    assert result["complete"] is True
    assert result["terms_generated"] == 147
    assert any(_is_associativity(item["formula"]) for item in result["proposals"])
    assert not any(_is_commutativity(item["formula"]) for item in result["proposals"])
    assert all(item["status"] == "CONJECTURE_SUPPORTED_ON_TRAIN" for item in result["proposals"])


def test_fingerprint_proposer_recovers_same_training_identity_set():
    corpus, digest = load_observation_corpus(FIXTURE)
    pairwise = propose_pairwise(corpus)
    fingerprint = propose_fingerprints(corpus)
    assert fingerprint["complete"] is True
    assert any(_is_associativity(item["formula"]) for item in fingerprint["proposals"])
    assert not any(_is_commutativity(item["formula"]) for item in fingerprint["proposals"])
    assert {
        _formula_identity_key(item["formula"]) for item in pairwise["proposals"]
    } == {
        _formula_identity_key(item["formula"]) for item in fingerprint["proposals"]
    }


def test_heldout_nonassociative_example_falsifies_training_supported_associativity():
    corpus, digest = load_observation_corpus(FIXTURE)
    result = run_proposer_comparison(corpus, digest)
    by_proposer = {item["proposer"]: item for item in result["proposers"]}
    for proposer_name in (PAIRWISE, FINGERPRINT):
        proposal = next(
            item for item in by_proposer[proposer_name]["proposals"]
            if _is_associativity(item["formula"])
        )
        heldout = next(
            item for item in result["heldout_evaluation"]["results"]
            if item["proposal_id"] == proposal["proposal_id"]
        )
        assert heldout["status"] == "REFUTED_BY_HELDOUT_EXAMPLE"
        assert heldout["counterexamples"][0]["example_id"] == "HELDOUT-C3-SUBTRACTION"


def test_fixed_template_lookup_is_baseline_and_is_refuted_by_same_heldout_control():
    corpus, digest = load_observation_corpus(FIXTURE)
    result = run_proposer_comparison(corpus, digest)
    assert result["fixed_lookup_baseline"]["proposer"] == "FIXED_ASSOCIATIVITY_TEMPLATE_LOOKUP"
    assert result["fixed_lookup_baseline"]["heldout_result"] == "REFUTED_BY_HELDOUT_EXAMPLE"
    assert result["heldout_examples_excluded_from_proposal_generation"] is True


def test_heldout_table_changes_do_not_change_either_training_proposers_output():
    corpus, digest = load_observation_corpus(FIXTURE)
    altered = copy.deepcopy(corpus)
    for example in altered["examples"]:
        if example["partition"] == "heldout":
            example["operation_table"] = list(reversed(example["operation_table"]))
    first_a = propose_pairwise(corpus)
    second_a = propose_pairwise(altered)
    first_b = propose_fingerprints(corpus)
    second_b = propose_fingerprints(altered)
    assert [p["proposal_id"] for p in first_a["proposals"]] == [
        p["proposal_id"] for p in second_a["proposals"]
    ]
    assert [p["proposal_id"] for p in first_b["proposals"]] == [
        p["proposal_id"] for p in second_b["proposals"]
    ]


def test_pair_budget_exhaustion_is_explicit_and_never_reported_complete():
    corpus, digest = load_observation_corpus(FIXTURE)
    result = propose_pairwise(corpus, max_pair_checks=1)
    assert result["complete"] is False
    assert result["stop_reason"] == "max_pair_checks exhausted"


def test_fingerprint_evaluation_budget_stops_before_partial_fingerprints_are_used():
    corpus, digest = load_observation_corpus(FIXTURE)
    result = propose_fingerprints(corpus, max_term_function_evaluations=1)
    assert result["complete"] is False
    assert result["stop_reason"] == "max_term_function_evaluations exhausted"
    assert result["proposals"] == []


@pytest.mark.parametrize(
    "change, message",
    [
        (lambda d: d["examples"][0].update({"carrier_size": True}), "integer"),
        (lambda d: d["examples"][0].update({"operation_table": [0]}), "carrier_size"),
        (lambda d: d["examples"][0]["operation_table"].__setitem__(0, 2), "carrier element"),
        (lambda d: d["operation"].update({"arity": 3}), "exactly one binary operation"),
        (lambda d: d["examples"][1].update({"id": "TRAIN-C2-ADD"}), "unique"),
        (lambda d: [e.update({"partition": "train"}) for e in d["examples"] if e["partition"] == "heldout"], "at least one held-out"),
    ],
)
def test_observation_corpus_rejects_malformed_or_unbalanced_evidence(change, message):
    document = _read_document()
    change(document)
    with pytest.raises(AxiomProposerError, match=message):
        validate_observation_corpus(document)


def test_invalid_proposer_budgets_are_rejected():
    corpus, digest = load_observation_corpus(FIXTURE)
    with pytest.raises(AxiomProposerError, match="variable_count"):
        run_proposer_comparison(corpus, digest, variable_count=4)
    with pytest.raises(AxiomProposerError, match="max_term_depth"):
        run_proposer_comparison(corpus, digest, max_term_depth=3)
    with pytest.raises(AxiomProposerError, match="SHA-256"):
        run_proposer_comparison(corpus, "not-a-digest")


def test_term_enumeration_budget_fails_closed():
    corpus, digest = load_observation_corpus(FIXTURE)
    with pytest.raises(AxiomProposerError, match="term budget exceeded"):
        propose_pairwise(corpus, max_terms=10)


def test_result_records_algorithmic_agreement_without_claiming_independence():
    corpus, digest = load_observation_corpus(FIXTURE)
    result = run_proposer_comparison(corpus, digest)
    assert result["algorithmic_agreement"]["common_proposal_count"] > 0
    assert "not independent scientific review" in result["algorithmic_agreement"]["agreement_scope"]
    assert "not proof" in result["assurance_boundary"]


def test_duplicate_json_keys_and_floating_point_observation_values_are_rejected(tmp_path):
    duplicate = tmp_path / "duplicate.json"
    duplicate.write_text('{"schema_id":"a","schema_id":"b"}', encoding="utf-8")
    with pytest.raises(AxiomProposerError, match="duplicate JSON object key"):
        load_observation_corpus(duplicate)
    floating = tmp_path / "floating.json"
    floating.write_text('{"x":0.5}', encoding="utf-8")
    with pytest.raises(AxiomProposerError, match="floating-point"):
        load_observation_corpus(floating)


def test_posthoc_finite_semigroup_countermodel_refutes_square_commutation_survivor():
    """Post-hoc adversarial follow-up; not part of the frozen preregistered split."""
    corpus, digest = load_observation_corpus(FIXTURE)
    proposer_result = run_proposer_comparison(corpus, digest)
    survivor_id = "EQ-382cf3be06f741b4"
    survivor = next(
        item for item in proposer_result["proposers"][0]["proposals"]
        if item["proposal_id"] == survivor_id
    )
    assert survivor["status"] == "CONJECTURE_SUPPORTED_ON_TRAIN"
    heldout_status = next(
        item["status"] for item in proposer_result["heldout_evaluation"]["results"]
        if item["proposal_id"] == survivor_id
    )
    assert heldout_status == "SUPPORTED_ON_ALL_HELDOUT_EXAMPLES"

    posthoc_corpus = json.loads(
        (ROOT / "fixtures" / "umsd_gen_posthoc_square_commutation_v1.json").read_text(
            encoding="utf-8"
        )
    )
    candidate, = posthoc_corpus["candidates"]
    result = search_finite_models(
        candidate,
        min_carrier_size=2,
        max_carrier_size=2,
    )
    serialized = result.as_dict()
    consequence = serialized["consequences"][0]
    assert result.search_complete is True
    assert consequence["status"] == COUNTERMODEL_FOUND
    witness = consequence["countermodel"]
    assert witness is not None
    assert witness["carrier_size"] == 2

    symbol = next(item for item in witness["symbols"] if item["symbol_id"] == "mul")
    table = {
        tuple(row["arguments"]): row["value"]
        for row in symbol["table"]
    }

    def multiply(left, right):
        return table[(left, right)]

    assert any(
        multiply(multiply(x, x), multiply(y, y))
        != multiply(multiply(y, y), multiply(x, x))
        for x in witness["carrier"]
        for y in witness["carrier"]
    )
    # The deterministic enumerator's first size-two semigroup countermodel is
    # the left-zero table x*y=x, recorded in row-major order.
    assert [row["value"] for row in symbol["table"]] == [0, 0, 1, 1]
