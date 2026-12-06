"""Tests for QPhase-N bounded proposer and formal CEGIS referee."""
import qphase_n_search as S


def test_synthesizes_single_gate_with_formal_proof():
    result = S.synthesize([("x", (2,))], n_qubits=5, max_depth=2,
                          time_limit=5, initial_examples=6, max_examples=12)
    assert result["status"] == "proved"
    assert result["proof"]["proof"] == "unsat"
    assert result["num_qubits"] == 5


def test_synthesizes_two_gate_circuit_with_formal_proof():
    target = [("cx", (0, 2)), ("t", (2,))]
    result = S.synthesize(target, n_qubits=8, max_depth=2,
                          time_limit=5, initial_examples=8, max_examples=16)
    assert result["status"] == "proved"
    assert len(result["operations"]) == 2
    assert result["proof"]["input_bits"] == 11


def test_identity_is_proved_without_search():
    result = S.synthesize([("x", (1,)), ("x", (1,))], n_qubits=4)
    assert result["status"] == "proved"
    assert result["operations"] == []
    assert result["search"]["rounds"] == 0


def test_depth_limit_is_reported_as_unresolved_not_failure_proof():
    result = S.synthesize([("x", (1,)), ("t", (1,))], n_qubits=3,
                          max_depth=0, time_limit=2, initial_examples=4, max_examples=8)
    assert result["status"] == "no-candidate-within-depth"
    assert result["proof"] is None


def test_search_state_budget_is_reported_explicitly():
    result = S.synthesize([("x", (0,)), ("t", (0,))], n_qubits=4,
                          max_depth=5, max_states=1, time_limit=2,
                          initial_examples=4, max_examples=8)
    assert result["status"] == "unresolved-search-budget"
    assert result["proof"] is None


def test_cegis_adds_counterexample_when_initial_sample_is_insufficient():
    # The first sample is |000>, on which T0 looks identical to identity.
    # The all-input Z3 miter must reject identity and force a second search round.
    result = S.synthesize([("t", (0,))], n_qubits=3, max_depth=1,
                          time_limit=5, initial_examples=1, max_examples=4, seed=7)
    assert result["status"] == "proved"
    assert result["search"]["rounds"] >= 2
    assert result["search"]["counterexamples"] >= 1
    assert result["proof"]["proof"] == "unsat"

def test_bidirectional_join_reconstructs_non_self_inverse_phase_gates():
    target = [("t", (0,)), ("cx", (0, 1)), ("tdg", (1,))]
    result = S.synthesize(target, n_qubits=3, max_depth=3,
                          time_limit=8, max_states=20_000,
                          initial_examples=8, max_examples=16)
    assert result["status"] == "proved"
    assert result["proof"]["proof"] == "unsat"
    assert len(result["operations"]) <= 3
    assert result["proposer"].startswith("QPhase-N bidirectional")


def test_bidirectional_search_finds_circuit_with_odd_depth_bound():
    target = [("cx", (0, 1)), ("t", (1,)), ("x", (0,))]
    result = S.synthesize(target, n_qubits=2, max_depth=3,
                          time_limit=8, max_states=20_000,
                          initial_examples=8, max_examples=16)
    assert result["status"] == "proved"
    assert result["proof"]["proof"] == "unsat"
    assert len(result["operations"]) <= 3


def test_commutation_predicate_is_sound_over_complete_three_qubit_domain():
    import qphase_n as Q

    gates = S._gate_vocabulary(3, range(3))
    for left in gates:
        for right in gates:
            if not S._gates_commute(left, right):
                continue
            for state in range(1 << 6):
                lr = Q.apply_sequence(state, (left, right), n_qubits=3)
                rl = Q.apply_sequence(state, (right, left), n_qubits=3)
                assert lr == rl, (left, right, state)


def test_canonical_append_rejects_only_redundant_adjacent_forms():
    x0 = ("x", (0,))
    x1 = ("x", (1,))
    t0 = ("t", (0,))
    t1 = ("t", (1,))
    tdg0 = ("tdg", (0,))
    cx01 = ("cx", (0, 1))

    assert not S._canonical_append((x1,), x0)  # commuting pair is key-ordered
    assert not S._canonical_append((x0,), x0)  # self-inverse pair
    assert not S._canonical_append((t0,), tdg0)  # phase inverse pair
    assert S._canonical_append((cx01,), t0)  # T on CX control commutes, sorted order permits it
    assert S._canonical_append((t1,), cx01)  # T on CX target does not commute
