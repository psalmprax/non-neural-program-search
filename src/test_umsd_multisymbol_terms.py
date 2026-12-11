"""Controls for the typed multi-symbol term grammar used by HIDDEN-001."""
from __future__ import annotations

from pathlib import Path

import pytest

from umsd.multisymbol_observations import load_evaluation_input, load_training_input
from umsd.multisymbol_terms import (
    MultiSymbolTermError,
    enumerate_terms,
    evaluate_term,
    term_depth,
    term_key,
    term_to_json,
    validate_term,
)

ROOT = Path(__file__).resolve().parent
TRAINING = ROOT / "fixtures" / "umsd_gen_hidden_001_training_v0.json"
EVALUATION = ROOT / "fixtures" / "umsd_gen_hidden_001_evaluation_v0.json"


def test_depth_zero_grammar_contains_only_variables_and_declared_constants():
    training, _ = load_training_input(TRAINING)
    result = enumerate_terms(training, variables=("x",), max_depth=0)
    assert result.depth_counts == ((0, 2),)
    assert result.terms == (("variable", "x"), ("constant", "c0"))
    assert result.combinations_examined == 0


def test_depth_one_grammar_enumerates_unary_and_binary_applications_once():
    training, _ = load_training_input(TRAINING)
    result = enumerate_terms(training, variables=("x",), max_depth=1)
    assert result.depth_counts == ((0, 2), (1, 6))
    assert len(result.terms) == 8
    assert len({term_key(term, training, variables=("x",)) for term in result.terms}) == 8
    assert ("apply", "f1", (("variable", "x"),)) in result.terms
    assert ("apply", "f0", (("variable", "x"), ("constant", "c0"))) in result.terms
    assert all(term_depth(term, training, variables=("x",)) <= 1 for term in result.terms)


def test_depth_two_counts_and_structural_depth_are_deterministic():
    training, _ = load_training_input(TRAINING)
    first = enumerate_terms(training, variables=("x",), max_depth=2)
    second = enumerate_terms(training, variables=("x",), max_depth=2)
    assert first == second
    assert first.depth_counts == ((0, 2), (1, 6), (2, 66))
    assert len(first.terms) == 74
    assert first.combinations_examined == 78
    assert max(term_depth(term, training, variables=("x",)) for term in first.terms) == 2


def test_enumerator_rejects_evaluation_artifacts():
    evaluation, _ = load_evaluation_input(EVALUATION)
    with pytest.raises(MultiSymbolTermError, match="requires a valid training artifact"):
        enumerate_terms(evaluation, variables=("x",), max_depth=1)


@pytest.mark.parametrize(
    "kwargs, message",
    [
        ({"max_depth": 3}, "max_depth"),
        ({"max_depth": True}, "booleans are not accepted"),
        ({"max_terms": 7}, "max_terms budget exhausted"),
        ({"max_combinations": 1}, "max_combinations budget exhausted"),
        ({"variables": ()}, "between 1 and 3"),
        ({"variables": ("x", "x")}, "duplicate variable"),
        ({"variables": ("x", "y", "z", "w")}, "between 1 and 3"),
    ],
)
def test_enumerator_budgets_and_variable_grammar_fail_closed(kwargs, message):
    training, _ = load_training_input(TRAINING)
    with pytest.raises(MultiSymbolTermError, match=message):
        enumerate_terms(training, **kwargs)


def test_typed_term_validation_and_json_serialization():
    training, _ = load_training_input(TRAINING)
    term = ("apply", "f0", (("variable", "x"), ("constant", "c0")))
    assert validate_term(term, training, variables=("x",)) == term
    assert term_to_json(term, training, variables=("x",)) == {
        "apply": {
            "symbol": "f0",
            "arguments": [{"variable": "x"}, {"constant": "c0"}],
        }
    }


@pytest.mark.parametrize(
    "term, variables, message",
    [
        (("variable", "y"), ("x",), "unbound variable"),
        (("constant", "f0"), ("x",), "not a declared constant"),
        (("apply", "c0", (("variable", "x"),)), ("x",), "not a declared function"),
        (("apply", "f0", (("variable", "x"),)), ("x",), "expects 2 arguments"),
        (("apply", "unknown", (("variable", "x"), ("variable", "x"))), ("x",), "not a declared function"),
        (["variable", "x"], ("x",), "non-empty tuple"),
    ],
)
def test_ill_typed_terms_are_rejected(term, variables, message):
    training, _ = load_training_input(TRAINING)
    with pytest.raises(MultiSymbolTermError, match=message):
        validate_term(term, training, variables=variables)


def test_term_evaluation_uses_the_declared_unary_binary_and_constant_tables():
    training, _ = load_training_input(TRAINING)
    c3 = training["examples"][1]
    nested = ("apply", "f0", (
        ("variable", "x"),
        ("apply", "f1", (("variable", "x"),)),
    ))
    assert evaluate_term(training, c3, nested, {"x": 1}) == 0
    assert evaluate_term(training, c3, ("constant", "c0"), {}) == 0
    assert evaluate_term(training, c3, ("apply", "f1", (("variable", "x"),)), {"x": 1}) == 2


def test_term_evaluation_rejects_missing_or_out_of_carrier_environment_values():
    training, _ = load_training_input(TRAINING)
    c3 = training["examples"][1]
    term = ("apply", "f1", (("variable", "x"),))
    with pytest.raises(MultiSymbolTermError, match="unbound variable"):
        evaluate_term(training, c3, term, {})
    with pytest.raises(MultiSymbolTermError, match="must be >= 0 and <= 2"):
        evaluate_term(training, c3, term, {"x": 3})
