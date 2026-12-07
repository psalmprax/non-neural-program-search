"""Tests for domain-neutral scientific discovery contracts."""
import numpy as np

import scientific_search as S


class DemoAdapter:
    domain_id = "demo-equation-discovery"

    def __init__(self, candidates, adjudication="VALID", stage_status="passed"):
        self.candidates = candidates
        self.adjudication_verdict = adjudication
        self.stage_status = stage_status

    def propose(self, problem, budget):
        return iter(self.candidates)

    def adjudicate(self, problem, candidate, budget):
        return S.Adjudication(self.adjudication_verdict, "symbolic-check", "independent residual check")

    def stability(self, problem, candidate, budget):
        return S.StageEvidence("stability", self.stage_status, "seed-sweep", "stable over held-out seeds")

    def forward_test(self, problem, candidate, budget):
        return S.StageEvidence("forward_test", self.stage_status, "frozen-forward-set", "passed unseen observations")

    def replicate(self, problem, candidate, budget):
        return S.StageEvidence("replication", self.stage_status, "independent-replication", "replicated")


def candidate(name, resources=None):
    return S.ScientificCandidate(name, {"equation": name}, "demo-proposer", resources or {})


def test_one_supported_candidate_is_not_called_unique_without_complete_search():
    result = S.run_scientific_search(DemoAdapter([candidate("a")]), {"target": "y"})
    assert result["decision"] == "INSUFFICIENT_EVIDENCE"
    assert result["validated_candidate_ids"] == ["a"]
    assert result["validated_candidates"][0]["payload"] == {"equation": "a"}


def test_unique_support_requires_complete_declared_proposal_space():
    result = S.run_scientific_search(
        DemoAdapter([candidate("a")]), {"target": "y"}, proposal_space_complete=True
    )
    assert result["decision"] == "UNIQUE_SUPPORT"


def test_multiple_candidates_are_preserved_as_multiple_hypotheses():
    result = S.run_scientific_search(
        DemoAdapter([candidate("a"), candidate("b")]), {"target": "y"},
        proposal_space_complete=True,
    )
    assert result["decision"] == "MULTI_HYPOTHESIS"
    assert result["validated_candidate_ids"] == ["a", "b"]


def test_unresolved_forward_validation_prevents_promotion():
    class UnresolvedForward(DemoAdapter):
        def forward_test(self, problem, candidate, budget):
            return S.StageEvidence("forward_test", "unresolved", "test", "holdout unavailable")

    result = S.run_scientific_search(
        UnresolvedForward([candidate("a")]), {"target": "y"},
        proposal_space_complete=True,
    )
    assert result["decision"] == "INSUFFICIENT_EVIDENCE"
    assert result["validated_candidate_ids"] == []


def test_invalid_candidate_is_not_promoted():
    result = S.run_scientific_search(
        DemoAdapter([candidate("bad")], adjudication="INVALID"),
        {"target": "y"}, proposal_space_complete=True,
    )
    assert result["decision"] == "NO_VALID_CANDIDATE"


def test_generic_resource_limits_filter_candidates_before_adjudication():
    result = S.run_scientific_search(
        DemoAdapter([candidate("too-large", {"memory_bytes": 2048, "solver_calls": 1}),
                     candidate("fits", {"memory_bytes": 512, "solver_calls": 1})]),
        {"target": "y"},
        budget=S.ScientificBudget(
            max_memory_bytes=1024, resource_limits={"solver_calls": 100}
        ),
        proposal_space_complete=True,
    )
    assert result["decision"] == "UNIQUE_SUPPORT"
    assert result["validated_candidate_ids"] == ["fits"]
    assert result["assessments"][0]["status"] == "rejected-resource-budget"


def test_duplicate_candidate_ids_are_not_double_counted():
    result = S.run_scientific_search(
        DemoAdapter([candidate("same"), candidate("same")]), {"target": "y"},
        proposal_space_complete=True,
    )
    assert result["decision"] == "UNIQUE_SUPPORT"
    assert result["validated_candidate_ids"] == ["same"]


def test_nnps_system_exposes_domain_adapter_pipeline():
    from nnps import System, ScientificBudget, ScientificCandidate

    class Adapter(DemoAdapter):
        def propose(self, problem, budget):
            assert isinstance(budget, ScientificBudget)
            return [ScientificCandidate("equation-1", {"formula": "y=x"},
                                        "symbolic-proposer", {"memory_bytes": 64})]

    result = System(log=lambda message: None).scientific_search(
        Adapter([]), {"observations": [1, 2, 3]},
        budget=ScientificBudget(max_memory_bytes=1024),
        proposal_space_complete=False,
    )
    assert result["decision"] == "INSUFFICIENT_EVIDENCE"
    assert result["validated_candidate_ids"] == ["equation-1"]


def test_proposal_space_completeness_must_be_explicit_boolean():
    import pytest
    with pytest.raises(TypeError):
        S.run_scientific_search(
            DemoAdapter([candidate("a")]), {"target": "y"},
            proposal_space_complete="true",
        )


def test_adapter_can_veto_unique_claim_for_incomplete_model_family():
    class BoundedAdapter(DemoAdapter):
        uniqueness_supported = False

    result = S.run_scientific_search(
        BoundedAdapter([candidate("a")]), {"target": "y"},
        proposal_space_complete=True,
    )
    assert result["validated_candidate_ids"] == ["a"]
    assert result["decision"] == "INSUFFICIENT_EVIDENCE"
    assert result["adapter_supports_unique"] is False
    assert result["unique_decision_allowed"] is False


def test_adapter_search_summary_is_returned_and_can_block_uniqueness():
    class IncompleteSearch(DemoAdapter):
        last_search_summary = {"complete": False, "evaluated_subsets": 3}

    result = S.run_scientific_search(
        IncompleteSearch([candidate("a")]), {"target": "y"},
        proposal_space_complete=True,
    )
    assert result["decision"] == "INSUFFICIENT_EVIDENCE"
    assert result["adapter_search_summary"]["evaluated_subsets"] == 3
    assert result["unique_decision_allowed"] is False


def test_normalised_rmse_is_relative_to_spread_not_to_magnitude():
    import numpy as np
    rng = np.random.default_rng(0)
    y = 100.0 + rng.normal(0.0, 1.0, size=2000)
    # Predicting the mean explains nothing. The old measure, which divided by
    # max(std, mean(|y|)), gave about 0.01 here and let such models pass a 0.03 gate.
    rmse, normalised = S.normalised_rmse(y, np.full_like(y, y.mean()))
    assert 0.95 < normalised < 1.05
    assert abs(rmse - y.std()) < 1e-9
    # Each column is centred on its own mean.
    matrix = np.column_stack([5.0 + rng.normal(0, 1, 500), -300.0 + rng.normal(0, 1, 500)])
    _rmse, normalised = S.normalised_rmse(matrix, np.tile(matrix.mean(axis=0), (500, 1)))
    assert 0.9 < normalised < 1.1
    # Exactly constant observations: an exact prediction scores zero and
    # round-off does not blow up.
    constant = np.full(50, 7.0)
    assert S.normalised_rmse(constant, constant)[1] == 0.0
    assert S.normalised_rmse(constant, constant + 1e-10)[1] < 1e-3


def test_every_numeric_adapter_uses_the_shared_error_measure():
    import numpy as np
    import dynamics_discovery, equation_discovery, materials_discovery
    import population_dynamics, reaction_network_discovery
    rng = np.random.default_rng(1)
    y = 250.0 + rng.normal(0.0, 2.0, size=400)
    for module in (equation_discovery, dynamics_discovery, population_dynamics,
                   reaction_network_discovery, materials_discovery):
        _rmse, normalised = module._normalised_rmse(y, np.full_like(y, y.mean()))
        assert 0.9 < normalised < 1.1, module.__name__


# ---------------------------------------------------------------------------
# Added 7 December 2026: values that are not finite numbers must not pass a
# gate. A comparison with NaN is always false, so "usage > limit" and
# "now >= deadline" silently let NaN through (docs/check_6bbdc0d.md, section 7).
# ---------------------------------------------------------------------------

def test_budget_refuses_limits_that_are_not_finite_numbers():
    import pytest
    nan, inf = float("nan"), float("inf")
    for bad in (nan, inf, -inf, 0, -1.0, True, "60", None):
        with pytest.raises((ValueError, TypeError)):
            S.ScientificBudget(time_limit_seconds=bad)
    for bad in (nan, inf, 2.5, 0, True, "10"):
        with pytest.raises((ValueError, TypeError)):
            S.ScientificBudget(max_candidates=bad)
    for bad in (nan, inf, 0, -5, True, "1024"):
        with pytest.raises((ValueError, TypeError)):
            S.ScientificBudget(max_memory_bytes=bad)
    for bad in ({"gates": nan}, {"gates": inf}, {"gates": -1}, {"gates": True}, {"gates": "5"}, {"": 5}, {7: 5}, [("gates", 5)]):
        with pytest.raises((ValueError, TypeError)):
            S.ScientificBudget(resource_limits=bad)
    # Ordinary budgets still work, with numpy numbers too.
    import numpy as np
    budget = S.ScientificBudget(time_limit_seconds=np.float64(2.0), max_candidates=np.int64(5),
                                max_memory_bytes=np.int64(1024), resource_limits={"gates": np.float32(5)})
    assert budget.violations({"memory_bytes": np.int64(512), "gates": np.int32(5)}) == []


def test_reported_usage_that_is_not_a_finite_number_is_a_violation():
    budget = S.ScientificBudget(max_memory_bytes=10, resource_limits={"gates": 5})
    fine = {"memory_bytes": 10, "gates": 5}
    assert budget.violations(fine) == []
    for bad in (float("nan"), float("inf"), -1, None, "3", True, [3]):
        for name in ("memory_bytes", "gates"):
            failures = budget.violations({**fine, name: bad})
            assert len(failures) == 1 and name in failures[0], (name, bad)
    assert len(budget.violations({})) == 2                          # both missing
    assert budget.violations(None) == ["reported resource_usage is not a mapping"]
    assert S.ScientificBudget().violations({"anything": float("nan")}) == []   # no limit, nothing to check
    huge = budget.violations({**fine, "gates": "x" * 10_000})
    assert len(huge[0]) < 200                                        # the message does not echo a long value


def test_candidate_reporting_nan_usage_is_rejected_not_promoted():
    result = S.run_scientific_search(
        DemoAdapter([candidate("nan-memory", {"memory_bytes": float("nan"), "solver_calls": 1}),
                     candidate("nan-calls", {"memory_bytes": 512, "solver_calls": float("nan")}),
                     candidate("fits", {"memory_bytes": 512, "solver_calls": 1})]),
        {"target": "y"},
        budget=S.ScientificBudget(max_memory_bytes=1024, resource_limits={"solver_calls": 100}),
        proposal_space_complete=True,
    )
    assert result["validated_candidate_ids"] == ["fits"]
    assert [row["status"] for row in result["assessments"][:2]] == ["rejected-resource-budget"] * 2


def test_only_the_value_true_allows_a_unique_decision():
    nan = float("nan")

    def decide(**attributes):
        adapter = DemoAdapter([candidate("a")])
        for name, value in attributes.items():
            setattr(adapter, name, value)
        return S.run_scientific_search(adapter, {"target": "y"}, proposal_space_complete=True)

    assert decide()["decision"] == "UNIQUE_SUPPORT"
    assert decide(uniqueness_supported=True, last_search_summary={"complete": True})["decision"] == "UNIQUE_SUPPORT"
    assert decide(last_search_summary={"evaluated": 3})["decision"] == "UNIQUE_SUPPORT"     # says nothing about completeness
    for value in (False, None, 0, 1, nan, "False", "yes"):
        result = decide(uniqueness_supported=value)
        assert result["decision"] == "INSUFFICIENT_EVIDENCE" and result["unique_decision_allowed"] is False, value
    for value in (False, None, 0, 1, nan, "False", "yes"):
        result = decide(last_search_summary={"complete": value})
        assert result["decision"] == "INSUFFICIENT_EVIDENCE" and result["unique_decision_allowed"] is False, value



# ---------------------------------------------------------------------------------------------
# The rule every regression adapter shares: a term must earn its place (7 December 2026).

def _alternating(count):
    return np.where(np.arange(count) % 2 == 0, 1.0, -1.0)


def test_pooled_spread_is_what_the_normalised_error_divides_by():
    rng = np.random.default_rng(3)
    actual = rng.normal(size=(50, 3)) * [1.0, 10.0, 0.1] + [100.0, 0.0, -5.0]
    predicted = actual + rng.normal(scale=0.2, size=actual.shape)
    rmse, normalised = S.normalised_rmse(actual, predicted)
    assert normalised == rmse / S.pooled_spread(actual)
    centred = actual - actual.mean(axis=0)
    assert abs(S.pooled_spread(actual) - np.sqrt(np.mean(centred ** 2))) < 1e-12
    assert abs(S.pooled_spread(np.full(10, 7.0)) - 7.0e-6) < 1e-15   # constant data: the floor, not zero


def test_term_support_keeps_a_term_that_matters_and_drops_one_that_does_not():
    actual = np.linspace(0.0, 10.0, 100)
    error = 0.1 * _alternating(100)
    redundant, records = S.term_support(actual, actual + error, [
        ("matters", actual + 10 * error),          # ten times worse without it
        ("spare", actual + 1.04 * error),          # 4% worse without it: below the 5% asked for
        ("just enough", actual + 1.06 * error),
        ("could not be refitted", None),           # not judged
    ], gain=0.05)
    assert redundant == ["spare"]
    assert [record["term"] for record in records] == ["matters", "spare", "just enough"]
    assert [record["helps"] for record in records] == [True, False, True]
    assert abs(records[0]["rmse_with"] - 0.1) < 1e-12 and abs(records[0]["rmse_without"] - 1.0) < 1e-12
    assert "pooled_rmse_with" not in records[0]    # one variable: nothing to pool


def test_term_support_judges_each_variable_but_not_against_the_whole():
    actual = np.column_stack([np.linspace(0.0, 1.0, 100), np.linspace(0.0, 50.0, 100)])
    wave = _alternating(100)

    def off_by(first, second):
        return actual + np.column_stack([first * wave, second * wave])

    redundant, records = S.term_support(actual, off_by(0.1, 1.0), [
        # Twice as bad for the small variable, the large one untouched. Pooled, that is 1.5%:
        # a pooled-only rule would drop a term that the small variable plainly needs.
        ("needed by the small variable", off_by(0.2, 1.0)),
        # Twice as bad for the small variable only because the other coefficients were refitted,
        # while the model as a whole predicts better without the term.
        ("side effect of the refit", off_by(0.2, 0.9)),
        ("does nothing", off_by(0.1, 1.0)),
    ], gain=0.05)
    assert redundant == ["side effect of the refit", "does nothing"]
    assert len(records[0]["rmse_with"]) == 2 and len(records[0]["rmse_without"]) == 2   # one per variable
    assert abs(records[0]["pooled_rmse_with"] - np.sqrt((0.01 + 1.0) / 2)) < 1e-12
    assert abs(records[0]["pooled_rmse_without"] - np.sqrt((0.04 + 1.0) / 2)) < 1e-12
    assert records[1]["pooled_rmse_without"] < records[1]["pooled_rmse_with"]


def test_term_support_on_exact_data_ignores_round_off():
    actual = np.linspace(1.0, 2.0, 50)
    redundant, _ = S.term_support(actual, actual, [
        ("zero coefficient", actual + 1e-13 * _alternating(50)),
        ("real", actual + 1e-3 * _alternating(50)),
    ], gain=0.05)
    assert redundant == ["zero coefficient"]


def test_term_support_refuses_settings_and_numbers_it_cannot_use():
    import pytest
    actual = np.linspace(0.0, 10.0, 100)
    error = 0.1 * _alternating(100)
    for bad in (float("nan"), float("inf"), -0.05, None, "0.05", True):
        with pytest.raises(ValueError, match="min_term_rmse_gain"):
            S.term_support(actual, actual + error, [("matters", actual + 10 * error)], gain=bad)
    # a comparison that cannot be computed does not count in the term's favour
    redundant, records = S.term_support(actual, actual + error, [("unknown", np.full(100, np.nan))], gain=0.05)
    assert redundant == ["unknown"] and records[0]["helps"] is False
    redundant, _ = S.term_support(actual, np.full(100, np.nan), [("matters", actual + 10 * error)], gain=0.05)
    assert redundant == ["matters"]


def test_term_support_on_splits_says_which_split_a_term_failed_on():
    def predict(x, model):
        return model[0] + model[1] * x + model[2] * x ** 2

    x_one, x_two = np.linspace(0.0, 1.0, 40), np.linspace(0.0, 1.0, 60)
    curved = (1.0, 2.0, 0.5)
    straight = (0.9, 2.5, 0.0)                     # what a refit without the square might give
    flat = (2.0, 0.0, 0.0)
    splits = [(x_one, predict(x_one, curved)),     # the square is real here
              (x_two, predict(x_two, straight))]   # and absent here
    reduced = [("x", flat), ("x^2", straight)]
    unsupported, records = S.term_support_on_splits(predict, curved, reduced, splits, gain=0.05)
    assert unsupported == ["x^2 (split 2)"]
    assert [len(rows) for rows in records] == [2, 2]
    assert [row["helps"] for row in records[0]] == [True, True]
    assert [row["helps"] for row in records[1]] == [True, False]
    # with a single split the names stay bare
    unsupported, records = S.term_support_on_splits(predict, curved, reduced, splits[1:], gain=0.05)
    assert unsupported == ["x^2"] and len(records) == 1
