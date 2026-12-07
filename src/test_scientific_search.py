"""Tests for domain-neutral scientific discovery contracts."""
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

