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
    _check_formula_on_example,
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
FIXTURE_V2 = ROOT / "fixtures" / "umsd_gen_axiom_observations_v2.json"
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



def _is_squares_commutation(formula):
    if set(formula) != {"forall"}:
        return False
    quantified = formula["forall"]
    variables = quantified["variables"]
    if len(variables) != 2 or len(set(variables)) != 2:
        return False
    body = quantified["body"]
    if set(body) != {"equals"}:
        return False
    left, right = [
        _json_to_term(item, "mul") for item in body["equals"]
    ]
    first, second = variables
    first_square = ("o", ("v", first), ("v", first))
    second_square = ("o", ("v", second), ("v", second))
    forward = ("o", first_square, second_square)
    reverse = ("o", second_square, first_square)
    return (left, right) in ((forward, reverse), (reverse, forward))


def _v2_document():
    return json.loads(FIXTURE_V2.read_text(encoding="utf-8"))


def _v2_example_operation(example, left, right):
    size = example["carrier_size"]
    return example["operation_table"][left * size + right]


def _v2_proposal_for(proposer_result, predicate):
    return next(item for item in proposer_result["proposals"] if predicate(item["formula"]))


def test_v2_observation_corpus_is_distinct_and_has_a_frozen_diverse_split():
    corpus, digest = load_observation_corpus(FIXTURE_V2)
    assert len(digest) == 64
    assert corpus["corpus_id"] == "UMSD-GEN-AXIOM-PROPOSERS-002"
    assert corpus["training_ids"] == [
        "TR-001", "TR-002", "TR-003", "TR-004", "TR-005", "TR-006"
    ]
    assert corpus["heldout_ids"] == ["HO-001", "HO-002", "HO-003"]
    assert [item["carrier_size"] for item in corpus["examples"]] == [
        2, 6, 3, 3, 4, 3, 3, 3, 4
    ]
    assert all(item["id"].startswith(("TR-", "HO-")) for item in corpus["examples"])


def test_v2_left_right_zero_and_rectangular_band_controls_have_noncommuting_idempotents():
    corpus, digest = load_observation_corpus(FIXTURE_V2)
    examples = {item["id"]: item for item in corpus["examples"]}
    for example_id in ("TR-003", "TR-004", "TR-005"):
        example = examples[example_id]
        for x in range(example["carrier_size"]):
            assert _v2_example_operation(example, x, x) == x
        assert any(
            _v2_example_operation(example, x, y)
            != _v2_example_operation(example, y, x)
            for x in range(example["carrier_size"])
            for y in range(example["carrier_size"])
        )


def test_v2_known_associativity_split_includes_non_group_semigroups_and_t2():
    corpus, digest = load_observation_corpus(FIXTURE_V2)
    examples = {item["id"]: item for item in corpus["examples"]}
    # Every training algebra is associative. The two positive held-out controls
    # are associative too; subtraction is deliberately non-associative.
    for example in corpus["examples"]:
        outcome, _, _ = _check_formula_on_example(
            _associativity_template_for_test(), "mul", example, 1_000_000
        )
        expected = example["id"] != "HO-002"
        assert outcome is expected, example["id"]
    # The four-element transformation monoid control is a non-group held-out
    # semigroup with noncommuting idempotents, unlike the group-heavy v1 split.
    t2 = examples["HO-003"]
    assert t2["carrier_size"] == 4
    # Under composition, T2 has three idempotents: the two constant maps
    # and the identity. The swap map (index 2) is an involution, not an
    # idempotent. The idempotents do not all commute.
    idempotents = [
        x for x in range(4) if _v2_example_operation(t2, x, x) == x
    ]
    assert idempotents == [0, 1, 3]
    assert _v2_example_operation(t2, 0, 3) != _v2_example_operation(t2, 3, 0)


def _associativity_template_for_test():
    return {
        "forall": {
            "variables": ["x", "y", "z"],
            "body": {
                "equals": [
                    {"apply": {"symbol": "mul", "arguments": [
                        {"apply": {"symbol": "mul", "arguments": [
                            {"variable": "x"}, {"variable": "y"}
                        ]}},
                        {"variable": "z"}
                    ]}},
                    {"apply": {"symbol": "mul", "arguments": [
                        {"variable": "x"},
                        {"apply": {"symbol": "mul", "arguments": [
                            {"variable": "y"}, {"variable": "z"}
                        ]}}
                    ]}}
                ]
            }
        }
    }


def test_v2_both_proposers_recover_associativity_but_not_commutativity_or_square_commutation():
    corpus, digest = load_observation_corpus(FIXTURE_V2)
    pairwise = propose_pairwise(corpus)
    fingerprint = propose_fingerprints(corpus)
    for result in (pairwise, fingerprint):
        assert result["complete"] is True
        assert any(_is_associativity(item["formula"]) for item in result["proposals"])
        assert not any(_is_commutativity(item["formula"]) for item in result["proposals"])
        assert not any(_is_squares_commutation(item["formula"]) for item in result["proposals"])
        assert all(item["status"] == "CONJECTURE_SUPPORTED_ON_TRAIN" for item in result["proposals"])
    assert {
        _formula_identity_key(item["formula"]) for item in pairwise["proposals"]
    } == {
        _formula_identity_key(item["formula"]) for item in fingerprint["proposals"]
    }


def test_v2_associativity_survives_positive_holdouts_and_is_refuted_by_subtraction():
    corpus, digest = load_observation_corpus(FIXTURE_V2)
    result = run_proposer_comparison(corpus, digest)
    examples = {item["id"]: item for item in corpus["examples"]}
    for proposer_name in (PAIRWISE, FINGERPRINT):
        proposer = next(item for item in result["proposers"] if item["proposer"] == proposer_name)
        proposal = _v2_proposal_for(proposer, _is_associativity)
        for example_id in ("HO-001", "HO-003"):
            outcome, _, _ = _check_formula_on_example(
                proposal["formula"], "mul", examples[example_id], 1_000_000
            )
            assert outcome is True
        outcome, _, counterexample = _check_formula_on_example(
            proposal["formula"], "mul", examples["HO-002"], 1_000_000
        )
        assert outcome is False
        assert counterexample is not None
        heldout = next(
            item for item in result["heldout_evaluation"]["results"]
            if item["proposal_id"] == proposal["proposal_id"]
        )
        assert heldout["status"] == "REFUTED_BY_HELDOUT_EXAMPLE"
        assert heldout["counterexamples"][0]["example_id"] == "HO-002"
    assert result["fixed_lookup_baseline"]["heldout_result"] == "REFUTED_BY_HELDOUT_EXAMPLE"


def test_v2_heldout_tables_do_not_leak_into_proposal_generation():
    corpus, digest = load_observation_corpus(FIXTURE_V2)
    altered = copy.deepcopy(corpus)
    for example in altered["examples"]:
        if example["partition"] == "heldout":
            example["operation_table"] = list(reversed(example["operation_table"]))
    for proposer in (propose_pairwise, propose_fingerprints):
        original = proposer(corpus)
        mutated = proposer(altered)
        assert [item["proposal_id"] for item in original["proposals"]] == [
            item["proposal_id"] for item in mutated["proposals"]
        ]
