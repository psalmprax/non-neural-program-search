"""Scientific equation-discovery adapter tests on synthetic known laws."""
from __future__ import annotations

import numpy as np

import scientific_search as S
from equation_discovery import SparsePolynomialEquationAdapter


def make_problem(seed=17, *, corrupt_forward=False, omit_replication=False):
    rng = np.random.default_rng(seed)

    def sample(n, low=-1.5, high=1.5):
        x = rng.uniform(low, high, size=(n, 2))
        y = 1.25 + 2.0 * x[:, 0] - 0.75 * np.square(x[:, 1])
        return x, y

    x_train, y_train = sample(180)
    x_adj, y_adj = sample(80)
    x_stability_a, y_stability_a = sample(100)
    x_stability_b, y_stability_b = sample(100, -1.2, 1.2)
    x_forward, y_forward = sample(100, -2.0, 2.0)
    if corrupt_forward:
        y_forward = y_forward + 3.0
    x_rep, y_rep = sample(100, -2.2, 2.2)
    problem = {
        "x_train": x_train, "y_train": y_train,
        "x_adjudication": x_adj, "y_adjudication": y_adj,
        "stability_splits": [
            {"x": x_stability_a, "y": y_stability_a},
            {"x": x_stability_b, "y": y_stability_b},
        ],
        "x_forward": x_forward, "y_forward": y_forward,
        "feature_names": ["position", "time"],
        "max_normalized_rmse": 1e-7,
        "forward_max_normalized_rmse": 1e-7,
        "replication_max_normalized_rmse": 1e-7,
        "max_coefficient_relative_drift": 1e-6,
    }
    if not omit_replication:
        problem.update({"x_replication": x_rep, "y_replication": y_rep})
    return problem


def run(adapter, problem, budget=None):
    return S.run_scientific_search(
        adapter, problem, budget=budget or S.ScientificBudget(
            time_limit_seconds=10, max_candidates=2000
        ), proposal_space_complete=False,
    )


def test_known_polynomial_law_is_recovered_and_validated_on_separate_splits():
    adapter = SparsePolynomialEquationAdapter(max_degree=2, max_terms=2)
    result = run(adapter, make_problem())
    assert result["domain"] == "quantitative-equation-discovery"
    assert result["adapter_search_summary"]["complete"] is True
    assert result["adapter_supports_unique"] is False
    assert result["decision"] in {"MULTI_HYPOTHESIS", "INSUFFICIENT_EVIDENCE"}
    assert result["validated_candidates"]
    assert adapter.last_search_summary["complete"] is True
    payloads = [row["payload"] for row in result["validated_candidates"]]
    assert any("position" in payload["equation"] and "time^2" in payload["equation"]
               for payload in payloads)
    assert all(len(row["stages"]) == 4 for row in result["assessments"]
               if row.get("status") == "validated")


def test_frozen_forward_failure_blocks_equation_promotion():
    adapter = SparsePolynomialEquationAdapter(max_degree=2, max_terms=2)
    result = run(adapter, make_problem(corrupt_forward=True))
    assert result["validated_candidates"] == []
    assert result["decision"] == "INSUFFICIENT_EVIDENCE"
    assert any(
        any(stage.get("stage") == "forward_test" and stage.get("status") == "failed"
            for stage in row.get("stages", []))
        for row in result["assessments"]
    )


def test_missing_replication_is_unresolved_not_success():
    adapter = SparsePolynomialEquationAdapter(max_degree=2, max_terms=2)
    result = run(adapter, make_problem(omit_replication=True))
    assert result["validated_candidates"] == []
    assert result["decision"] == "INSUFFICIENT_EVIDENCE"
    assert any(row["status"] == "unresolved" for row in result["assessments"])


def test_candidate_budget_is_reported_as_incomplete_proposal_search():
    adapter = SparsePolynomialEquationAdapter(max_degree=3, max_terms=4)
    budget = S.ScientificBudget(time_limit_seconds=10, max_candidates=3)
    result = run(adapter, make_problem(), budget)
    assert result["proposed"] <= 3
    assert adapter.last_search_summary["complete"] is False


def test_replicated_noise_or_wrong_law_is_not_mistaken_for_exact_equation():
    problem = make_problem()
    problem["y_replication"] = problem["y_replication"] + 5.0
    adapter = SparsePolynomialEquationAdapter(max_degree=2, max_terms=2)
    result = run(adapter, problem)
    assert result["validated_candidates"] == []
    assert result["decision"] == "INSUFFICIENT_EVIDENCE"


def test_invalid_equation_discovery_configuration_rejected():
    import pytest
    with pytest.raises(ValueError):
        SparsePolynomialEquationAdapter(max_degree=0)
    with pytest.raises(ValueError):
        SparsePolynomialEquationAdapter(max_terms=-1)
    with pytest.raises(ValueError):
        SparsePolynomialEquationAdapter(max_basis_terms=0)


def test_basis_truncation_is_bounded_and_never_reported_as_complete():
    rng = np.random.default_rng(42)
    x = rng.normal(size=(80, 12))
    y = 1.0 + 2.0 * x[:, 0]
    adapter = SparsePolynomialEquationAdapter(
        max_degree=4, max_terms=2, max_basis_terms=7
    )
    result = run(
        adapter,
        {
            "x_train": x, "y_train": y,
            "x_adjudication": x[:20], "y_adjudication": y[:20],
        },
        S.ScientificBudget(time_limit_seconds=5, max_candidates=3),
    )
    assert adapter.last_search_summary["basis_terms"] == 7
    assert adapter.last_search_summary["basis_truncated"] is True
    assert adapter.last_search_summary["complete"] is False
    assert result["proposed"] <= 3


def test_bounded_polynomial_adapter_never_claims_global_unique_law():
    adapter = SparsePolynomialEquationAdapter(max_degree=2, max_terms=2)
    result = S.run_scientific_search(
        adapter, make_problem(),
        budget=S.ScientificBudget(time_limit_seconds=10, max_candidates=2000),
        proposal_space_complete=True,
    )
    assert result["adapter_search_summary"]["complete"] is True
    assert result["adapter_supports_unique"] is False
    assert result["unique_decision_allowed"] is False
    assert result["decision"] != "UNIQUE_SUPPORT"
