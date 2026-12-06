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
