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


# ---------------------------------------------------------------------------
# Added 7 December 2026 for the faults recorded in docs/check_6bbdc0d.md:
# noisy data, null data, non-minimal supports and forward data that do not
# extrapolate. Every test above uses exact planted data.
# ---------------------------------------------------------------------------

def _noisy_problem(law, n_features, seed, *, noise=0.01, forward_high=4.0, low=1.0, high=3.0):
    rng = np.random.default_rng(seed)
    spread = float(np.std(law(rng.uniform(low, high, size=(4000, n_features)))))

    def sample(n, a=low, b=high):
        x = rng.uniform(a, b, size=(n, n_features))
        return x, law(x) + rng.normal(0.0, noise * spread, size=n)

    x_train, y_train = sample(200)
    x_adj, y_adj = sample(100)
    s1, s2 = sample(120), sample(120)
    x_forward, y_forward = sample(120, low, forward_high)
    x_rep, y_rep = sample(120, low, forward_high)
    return {
        "x_train": x_train, "y_train": y_train,
        "x_adjudication": x_adj, "y_adjudication": y_adj,
        "stability_splits": [{"x": s1[0], "y": s1[1]}, {"x": s2[0], "y": s2[1]}],
        "x_forward": x_forward, "y_forward": y_forward,
        "x_replication": x_rep, "y_replication": y_rep,
    }


def _stage(row, name):
    return next((stage for stage in row.get("stages", []) if stage.get("stage") == name), None)


def test_noisy_true_law_is_validated_alone_without_its_supersets():
    # Before: F = m*a with 1% noise came back with 37 validated candidates,
    # the true one plus every support that added terms with coefficients near zero.
    for seed in range(3):
        adapter = SparsePolynomialEquationAdapter(max_degree=3, max_terms=3)
        result = run(adapter, _noisy_problem(lambda x: x[:, 0] * x[:, 1], 2, 100 + seed),
                     S.ScientificBudget(time_limit_seconds=60, max_candidates=20000))
        validated = result["validated_candidates"]
        assert [row["payload"]["terms"] for row in validated] == [[[0, 1]]]
        assert abs(validated[0]["payload"]["coefficients"][0] - 1.0) < 0.02
        rejected = [row for row in result["assessments"]
                    if row.get("status") == "rejected" and "can be removed" in _stage(row, "adjudication")["evidence"]]
        assert rejected                      # supersets were seen and turned down


def test_pure_noise_far_from_zero_validates_nothing():
    # Before: y = 100 + noise, independent of x, validated all 16 candidates,
    # because the error was divided by the mean of y.
    rng = np.random.default_rng(900)

    def sample(n, high=3.0):
        return rng.uniform(1.0, high, size=(n, 2)), 100.0 + rng.normal(0.0, 1.0, size=n)

    x_train, y_train = sample(200)
    x_adj, y_adj = sample(100)
    s1, s2 = sample(120), sample(120)
    x_forward, y_forward = sample(120, 4.0)
    x_rep, y_rep = sample(120, 4.0)
    problem = {
        "x_train": x_train, "y_train": y_train, "x_adjudication": x_adj, "y_adjudication": y_adj,
        "stability_splits": [{"x": s1[0], "y": s1[1]}, {"x": s2[0], "y": s2[1]}],
        "x_forward": x_forward, "y_forward": y_forward, "x_replication": x_rep, "y_replication": y_rep,
    }
    result = run(SparsePolynomialEquationAdapter(max_degree=2, max_terms=2), problem)
    assert result["proposed"] == 16
    assert result["validated_candidates"] == []
    assert all(row["status"] == "rejected" for row in result["assessments"])


def test_forward_split_inside_the_training_range_leaves_the_forward_test_unresolved():
    problem = _noisy_problem(lambda x: x[:, 0] * x[:, 1], 2, 7, forward_high=3.0)
    result = run(SparsePolynomialEquationAdapter(max_degree=3, max_terms=3), problem,
                 S.ScientificBudget(time_limit_seconds=60, max_candidates=20000))
    assert result["validated_candidates"] == []
    forward = [_stage(row, "forward_test") for row in result["assessments"] if _stage(row, "forward_test")]
    assert forward and all(stage["status"] == "unresolved" for stage in forward)
    assert all(stage["details"]["extrapolation_fraction"] < 0.2 for stage in forward)
    assert "inside the training range" in forward[0]["evidence"]


def test_wrong_functional_form_is_not_validated_when_the_forward_split_extrapolates():
    # sin(x) on [1, 3] is fitted well by a quadratic there, and used to pass
    # every gate when no split left that range.
    for seed in range(3):
        problem = _noisy_problem(lambda x: np.sin(x[:, 0]), 1, 40 + seed)
        result = run(SparsePolynomialEquationAdapter(max_degree=3, max_terms=3), problem)
        assert result["validated_candidates"] == []
        assert any(_stage(row, "forward_test") and _stage(row, "forward_test")["status"] == "failed"
                   for row in result["assessments"])


def test_extrapolation_rule_can_be_switched_off_only_explicitly():
    problem = _noisy_problem(lambda x: x[:, 0] * x[:, 1], 2, 7, forward_high=3.0)
    problem["min_forward_extrapolation_fraction"] = 0.0
    result = run(SparsePolynomialEquationAdapter(max_degree=3, max_terms=3), problem,
                 S.ScientificBudget(time_limit_seconds=60, max_candidates=20000))
    assert [row["payload"]["terms"] for row in result["validated_candidates"]] == [[[0, 1]]]


def test_new_equation_thresholds_are_validated():
    import pytest
    with pytest.raises(ValueError):
        SparsePolynomialEquationAdapter(min_term_rmse_gain=-0.1)
    with pytest.raises(ValueError):
        SparsePolynomialEquationAdapter(min_forward_extrapolation_fraction=1.5)
    with pytest.raises(ValueError):
        SparsePolynomialEquationAdapter(min_term_rmse_gain=float("nan"))


def test_nan_thresholds_validate_nothing():
    # "error > NaN" is false, so a NaN threshold would let every candidate through
    # if the gates were written that way round.
    import pytest
    nan = float("nan")
    for key in ("max_normalized_rmse", "forward_max_normalized_rmse", "replication_max_normalized_rmse",
                "max_coefficient_relative_drift", "min_forward_extrapolation_fraction", "min_term_rmse_gain"):
        problem = _noisy_problem(lambda x: x[:, 0] * x[:, 1], 2, 3)
        problem[key] = nan
        result = run(SparsePolynomialEquationAdapter(max_degree=2, max_terms=2), problem)
        assert result["validated_candidates"] == [], key
    for name in ("max_normalized_rmse", "max_coefficient_relative_drift"):
        with pytest.raises(ValueError):
            SparsePolynomialEquationAdapter(**{name: nan})



def test_a_term_that_one_batch_of_data_supports_fails_on_the_stability_splits():
    # The training and adjudication values carry a small x1^2 effect; the stability splits do
    # not. The support with x1^2 passes adjudication and its coefficients drift little, so only
    # the term check on the stability splits can stop it (added with the noise measurement of
    # 7 December 2026: one held-out split lets a do-nothing term through about once in a
    # hundred times when it has 30 samples).
    law = lambda x: 2.0 + 3.0 * x[:, 0] - 1.5 * x[:, 0] * x[:, 1]
    problem = _noisy_problem(law, 2, 5)
    for key in ("train", "adjudication"):
        problem[f"y_{key}"] = problem[f"y_{key}"] + 0.05 * problem[f"x_{key}"][:, 1] ** 2
    result = run(SparsePolynomialEquationAdapter(max_degree=2, max_terms=3), problem)
    assert result["validated_candidates"] == []
    passed = {tuple(sorted(record["term"] for record in row["stages"][0]["details"]["term_support"])): row
              for row in result["assessments"] if row["stages"] and row["stages"][0]["verdict"] == "VALID"}
    assert ("x0", "x0*x1", "x1^2") in passed
    stability = _stage(passed[("x0", "x0*x1", "x1^2")], "stability")
    assert stability["status"] == "failed"
    assert "x1^2 (split 1)" in stability["evidence"] and "x1^2 (split 2)" in stability["evidence"]
    assert stability["details"]["max_relative_drift"] <= stability["details"]["threshold"]


def test_term_gain_given_with_the_problem_must_be_a_finite_non_negative_number():
    law = lambda x: 2.0 + 3.0 * x[:, 0] - 1.5 * x[:, 0] * x[:, 1]
    for bad in (float("nan"), float("inf"), -1.0, "much"):
        problem = _noisy_problem(law, 2, 5)
        problem["min_term_rmse_gain"] = bad
        result = run(SparsePolynomialEquationAdapter(max_degree=2, max_terms=3), problem)
        assert result["validated_candidates"] == []
        assert any(row["status"] == "unresolved" and "term-support check could not be run" in row["stages"][0]["evidence"]
                   for row in result["assessments"])
