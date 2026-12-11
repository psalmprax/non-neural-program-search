"""Fail-closed tests for the HIDDEN-001 multi-symbol observation boundary."""
from __future__ import annotations

import copy
import json
import itertools
from pathlib import Path

import pytest

from umsd.multisymbol_observations import (
    MultiSymbolObservationError,
    apply_symbol,
    assert_compatible_signatures,
    load_evaluation_input,
    load_observation_artifact,
    load_training_input,
    validate_observation_artifact,
)

ROOT = Path(__file__).resolve().parent
TRAINING = ROOT / "fixtures" / "umsd_gen_hidden_001_training_v0.json"
EVALUATION = ROOT / "fixtures" / "umsd_gen_hidden_001_evaluation_v0.json"
SCHEMA = ROOT.parent / "schemas" / "umsd_gen_multisymbol_observations_v1.schema.json"


def _training():
    return json.loads(TRAINING.read_text(encoding="utf-8"))


def _evaluation():
    return json.loads(EVALUATION.read_text(encoding="utf-8"))


def test_separate_draft_artifacts_validate_and_share_the_same_signature():
    training, train_digest = load_training_input(TRAINING)
    evaluation, eval_digest = load_evaluation_input(EVALUATION)
    assert len(train_digest) == len(eval_digest) == 64
    assert training["partition"] == "training"
    assert evaluation["partition"] == "evaluation"
    assert training["corpus_id"] == evaluation["corpus_id"]
    assert training["signature"] == evaluation["signature"]
    assert_compatible_signatures(training, evaluation)
    assert [item["id"] for item in training["examples"]] == ["TR-001", "TR-002", "TR-003"]
    assert [item["id"] for item in evaluation["examples"]] == ["HO-001", "HO-004"]


def test_training_loader_never_returns_evaluation_rows_and_refuses_evaluation_file():
    training, _digest = load_training_input(TRAINING)
    assert all(item["id"].startswith("TR-") for item in training["examples"])
    assert not any(item["id"].startswith("HO-") for item in training["examples"])
    with pytest.raises(MultiSymbolObservationError, match="refusing to load 'evaluation'"):
        load_training_input(EVALUATION)


def test_evaluation_loader_refuses_training_file():
    with pytest.raises(MultiSymbolObservationError, match="refusing to load 'training'"):
        load_evaluation_input(TRAINING)


def test_multi_symbol_signature_is_neutral_binary_unary_and_constant():
    artifact, _digest = load_training_input(TRAINING)
    assert artifact["signature"]["carrier_sort"] == "Carrier"
    assert artifact["signature"]["symbols"] == [
        {"id": "f0", "kind": "function", "arity": 2},
        {"id": "f1", "kind": "function", "arity": 1},
        {"id": "c0", "kind": "constant", "arity": 0},
    ]


def test_symbol_evaluation_uses_canonical_row_major_argument_order():
    artifact, _digest = load_training_input(TRAINING)
    s3 = artifact["examples"][2]
    # The non-commuting S3 table distinguishes f0(1, 2) from f0(2, 1).
    assert apply_symbol(artifact, s3, "f0", (1, 2)) == 4
    assert apply_symbol(artifact, s3, "f0", (2, 1)) == 3
    assert apply_symbol(artifact, s3, "f1", (3,)) == 4
    assert apply_symbol(artifact, s3, "c0") == 0


def test_training_group_controls_satisfy_the_recorded_inverse_tables():
    artifact, _digest = load_training_input(TRAINING)
    for example in artifact["examples"]:
        identity = apply_symbol(artifact, example, "c0")
        for value in range(example["carrier_size"]):
            inverse = apply_symbol(artifact, example, "f1", (value,))
            assert apply_symbol(artifact, example, "f0", (identity, value)) == value
            assert apply_symbol(artifact, example, "f0", (value, identity)) == value
            assert apply_symbol(artifact, example, "f0", (inverse, value)) == identity
            assert apply_symbol(artifact, example, "f0", (value, inverse)) == identity
        for x, y, z in itertools.product(range(example["carrier_size"]), repeat=3):
            assert apply_symbol(
                artifact, example, "f0", (apply_symbol(artifact, example, "f0", (x, y)), z)
            ) == apply_symbol(
                artifact, example, "f0", (x, apply_symbol(artifact, example, "f0", (y, z)))
            )


def test_positive_evaluation_group_control_is_associative_and_has_both_inverses():
    artifact, _digest = load_evaluation_input(EVALUATION)
    example = artifact["examples"][0]
    identity = apply_symbol(artifact, example, "c0")
    for x in range(example["carrier_size"]):
        inverse = apply_symbol(artifact, example, "f1", (x,))
        assert apply_symbol(artifact, example, "f0", (identity, x)) == x
        assert apply_symbol(artifact, example, "f0", (x, identity)) == x
        assert apply_symbol(artifact, example, "f0", (inverse, x)) == identity
        assert apply_symbol(artifact, example, "f0", (x, inverse)) == identity
    for x, y, z in itertools.product(range(example["carrier_size"]), repeat=3):
        assert apply_symbol(
            artifact, example, "f0", (apply_symbol(artifact, example, "f0", (x, y)), z)
        ) == apply_symbol(
            artifact, example, "f0", (x, apply_symbol(artifact, example, "f0", (y, z)))
        )


def test_evaluation_negative_control_is_a_monoid_but_the_supplied_unary_map_is_not_inverse():
    artifact, _digest = load_evaluation_input(EVALUATION)
    monoid = artifact["examples"][1]
    identity = apply_symbol(artifact, monoid, "c0")
    assert apply_symbol(artifact, monoid, "f0", (identity, 1)) == 1
    assert apply_symbol(artifact, monoid, "f0", (1, identity)) == 1
    inverse_candidate = apply_symbol(artifact, monoid, "f1", (1,))
    assert apply_symbol(artifact, monoid, "f0", (inverse_candidate, 1)) != identity
    assert apply_symbol(artifact, monoid, "f0", (1, inverse_candidate)) != identity


def test_schema_document_describes_the_neutral_signature_and_partition_split():
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert schema["properties"]["schema_id"]["const"] == "UMSD-GEN-MULTISYMBOL-OBSERVATIONS"
    assert schema["properties"]["partition"]["enum"] == ["training", "evaluation"]
    assert set(schema["required"]) == {
        "schema_id", "schema_version", "corpus_id", "artifact_id",
        "partition", "signature", "examples",
    }


@pytest.mark.parametrize(
    "mutate, message",
    [
        (lambda d: d["examples"][0]["interpretations"].pop(), "exactly one interpretation"),
        (lambda d: d["examples"][0]["interpretations"][0].update({"values": [0]}), "exactly carrier_size"),
        (lambda d: d["examples"][0]["interpretations"][0]["values"].__setitem__(0, True), "booleans are not accepted"),
        (lambda d: d["examples"][0]["interpretations"][0]["values"].__setitem__(0, 2), "must be >= 0 and <= 1"),
        (lambda d: d["signature"]["symbols"][1].update({"arity": 0}), "must be >= 1 and <= 3"),
        (lambda d: d["signature"]["symbols"][2].update({"arity": 1}), "must be >= 0 and <= 0"),
        (lambda d: d["signature"]["symbols"][1].update({"id": "f0"}), "duplicate symbol identifier"),
        (lambda d: d["examples"][0]["interpretations"][0].update({"symbol_id": "f1"}), "signature order"),
        (lambda d: d["examples"][0].update({"carrier_size": True}), "booleans are not accepted"),
        (lambda d: d.update({"partition": []}), "must be exactly 'training' or 'evaluation'"),
    ],
)
def test_malformed_signature_and_function_tables_fail_closed(mutate, message):
    document = _training()
    mutate(document)
    with pytest.raises(MultiSymbolObservationError, match=message):
        validate_observation_artifact(document, expected_partition="training")


def test_unknown_fields_are_rejected_at_artifact_and_example_levels():
    document = _training()
    document["examples"][0]["unexpected"] = "not part of the example schema"
    with pytest.raises(
        MultiSymbolObservationError,
        match="must contain exactly id, carrier_size and interpretations",
    ):
        validate_observation_artifact(document)
    document = _training()
    document["unexpected"] = True
    with pytest.raises(MultiSymbolObservationError, match="fields must be exactly"):
        validate_observation_artifact(document)


def test_compatible_artifacts_reject_mismatched_corpus_or_symbol_signature():
    training, _ = load_training_input(TRAINING)
    evaluation, _ = load_evaluation_input(EVALUATION)
    wrong_corpus = copy.deepcopy(evaluation)
    wrong_corpus["corpus_id"] = "OTHER-CORPUS"
    with pytest.raises(MultiSymbolObservationError, match="same corpus"):
        assert_compatible_signatures(training, wrong_corpus)
    wrong_signature = copy.deepcopy(evaluation)
    wrong_signature["signature"]["symbols"][0]["arity"] = 1
    with pytest.raises(MultiSymbolObservationError, match="signatures do not match"):
        assert_compatible_signatures(training, wrong_signature)
    overlapping = copy.deepcopy(evaluation)
    overlapping["examples"][0]["id"] = training["examples"][0]["id"]
    with pytest.raises(MultiSymbolObservationError, match="identifiers must be disjoint"):
        assert_compatible_signatures(training, overlapping)
    same_artifact = copy.deepcopy(evaluation)
    same_artifact["artifact_id"] = training["artifact_id"]
    with pytest.raises(MultiSymbolObservationError, match="distinct identifiers"):
        assert_compatible_signatures(training, same_artifact)


def test_training_artifact_cannot_evaluate_a_row_from_the_separate_evaluation_file():
    training, _ = load_training_input(TRAINING)
    evaluation, _ = load_evaluation_input(EVALUATION)
    with pytest.raises(MultiSymbolObservationError, match="exact member of the supplied partition"):
        apply_symbol(training, evaluation["examples"][0], "f0", (1, 2))


def test_duplicate_json_keys_floats_and_nonstandard_constants_are_rejected(tmp_path):
    base = _training()
    duplicate = json.dumps(base).replace('"artifact_id": "A-TRAIN-001",', '"artifact_id": "A-TRAIN-001", "artifact_id": "A-OTHER",')
    float_payload = json.dumps(base).replace('"carrier_size": 2,', '"carrier_size": 2.0,', 1)
    nonstandard = json.dumps(base).replace('"carrier_size": 2,', '"carrier_size": NaN,', 1)
    for name, payload, message in (
        ("duplicate", duplicate, "duplicate JSON object key"),
        ("float", float_payload, "floating-point JSON number"),
        ("constant", nonstandard, "non-standard JSON constant"),
    ):
        path = tmp_path / f"{name}.json"
        path.write_text(payload, encoding="utf-8")
        with pytest.raises(MultiSymbolObservationError, match=message):
            load_observation_artifact(path)


def test_apply_symbol_rejects_bad_arity_and_out_of_carrier_arguments():
    artifact, _ = load_training_input(TRAINING)
    example = artifact["examples"][0]
    with pytest.raises(MultiSymbolObservationError, match="expects 2 arguments"):
        apply_symbol(artifact, example, "f0", (0,))
    with pytest.raises(MultiSymbolObservationError, match="must be >= 0 and <= 1"):
        apply_symbol(artifact, example, "f1", (2,))
    with pytest.raises(MultiSymbolObservationError, match="takes no arguments"):
        apply_symbol(artifact, example, "c0", (0,))
    with pytest.raises(MultiSymbolObservationError, match="tuple or list"):
        apply_symbol(artifact, example, "f0", 0)
