"""Tests for the QPhase-N multi-proposer ensemble and shared referee."""
import qphase_n as Q
import qphase_n_ensemble as E


def test_ensemble_returns_only_shared_referee_proved_candidates():
    target = [("x", (0,)), ("x", (0,)), ("cx", (0, 1)), ("t", (1,))]
    result = E.synthesize_ensemble(
        target, n_qubits=3, time_limit=5, max_depth=3,
        initial_examples=6, max_examples=12, mutation_count=12,
    )
    assert result["status"] == "proved"
    assert result["proof"]["proof"] == "unsat"
    assert result["proposer"].startswith("QPhase-N multi-proposer")
    assert result["search"]["adjudicated_count"] >= 1
    candidate = [(op["name"], tuple(op["targets"])) for op in result["operations"]]
    assert Q.verify_equivalence(target, candidate, n_qubits=3)["status"] == "equivalent"


def test_algebraic_rewriter_cancels_inverse_and_orders_commuting_gates():
    target = [("x", (1,)), ("x", (1,)), ("t", (1,)), ("t", (0,))]
    rewritten = E._normal_form(target)
    assert rewritten == (("t", (0,)), ("t", (1,)))
    assert Q.verify_equivalence(target, rewritten, n_qubits=2)["status"] == "equivalent"


def test_mutations_preserve_semantics_under_independent_referee():
    target = [("cx", (0, 1)), ("t", (1,)), ("x", (0,))]
    for candidate in E._mutation_candidates(target, seed=19, count=30):
        assert Q.verify_equivalence(target, candidate, n_qubits=2)["status"] == "equivalent"


def test_ensemble_does_not_promote_candidate_without_unsat_referee(monkeypatch):
    original = Q.verify_equivalence

    def unknown(*args, **kwargs):
        return {"status": "unresolved", "method": "test", "input_bits": 4,
                "domain": "test", "counterexample": None}

    monkeypatch.setattr(Q, "verify_equivalence", unknown)
    result = E.synthesize_ensemble(
        [("x", (0,))], n_qubits=1, time_limit=2, max_depth=1,
        initial_examples=1, max_examples=2, mutation_count=0,
    )
    assert result["status"] in {"unresolved-z3-unknown", "unresolved-timeout"}
    assert result["proof"] is None
    monkeypatch.setattr(Q, "verify_equivalence", original)


def test_candidate_ranking_is_gate_count_then_depth_not_acceptance():
    assert E._circuit_depth((("x", (0,)), ("x", (1,)))) == 1
    assert E._circuit_depth((("x", (0,)), ("cx", (0, 1)))) == 2
