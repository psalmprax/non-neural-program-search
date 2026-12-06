"""Tests for QPhase-N resource accounting and hard budgets."""
import qphase_n_resources as R
import qphase_n_ensemble as E


def test_61_qubits_is_allowed_and_62_is_over_the_default_ceiling():
    budget = R.QuantumResourceBudget()
    within = R.estimate_resources([("x", (60,))], n_qubits=61)
    above = R.estimate_resources([("x", (61,))], n_qubits=62)
    assert R.budget_violations(within, budget) == []
    assert any("allocated_qubits=62" in item
               for item in R.budget_violations(above, budget))


def test_resource_estimator_counts_gate_cost_and_parallel_depth():
    operations = [
        ("x", (0,)), ("t", (1,)), ("cx", (0, 1)),
        ("t", (0,)), ("cx", (1, 2)),
    ]
    measured = R.estimate_resources(operations, n_qubits=3, ancilla_qubits=1)
    assert measured["allocated_qubits"] == 3
    assert measured["logical_qubits"] == 2
    assert measured["ancilla_qubits"] == 1
    assert measured["gate_count"] == 5
    assert measured["two_qubit_gates"] == 2
    assert measured["t_count"] == 2
    assert measured["depth_estimate"] == 3
    assert measured["t_depth_estimate"] == 2


def test_ensemble_enforces_less_than_62_qubits_by_default():
    result = E.synthesize_ensemble([("x", (0,))], n_qubits=62, time_limit=1)
    assert result["status"] == "resource-budget-exceeded"
    assert result["proof"] is None
    assert result["optimality"]["optimality_proven"] is False


def test_algebraic_proposer_can_find_zero_gate_candidate_under_gate_budget():
    result = E.synthesize_ensemble(
        [("x", (0,)), ("x", (0,))], n_qubits=3,
        time_limit=3, max_depth=3, mutation_count=0,
        resource_budget={"max_qubits": 61, "max_gates": 0},
    )
    assert result["status"] == "proved"
    assert result["operations"] == []
    assert result["resource_usage"]["gate_count"] == 0
    assert result["optimality"]["status"] == "best-known-not-proven-optimal"
    assert result["optimality"]["optimality_proven"] is False


def test_candidate_over_two_qubit_budget_is_not_adjudicated_as_accepted():
    result = E.synthesize_ensemble(
        [("cx", (0, 1))], n_qubits=2, time_limit=2,
        max_depth=1, mutation_count=0,
        resource_budget={"max_qubits": 61, "max_two_qubit_gates": 0},
    )
    assert result["status"] == "no-candidate-within-resource-budget"
    assert result["proof"] is None


def test_coupling_map_estimates_restore_swaps_and_two_qubit_overhead():
    routed = R.estimate_resources(
        [("cx", (0, 2))], n_qubits=3, coupling_map=[(0, 1), (1, 2)]
    )
    assert routed["routing_feasible"] is True
    assert routed["routing_swap_estimate"] == 2
    assert routed["routed_two_qubit_gate_estimate"] == 7


def test_disconnected_hardware_topology_rejects_unroutable_cx():
    budget = R.QuantumResourceBudget(
        max_qubits=61, coupling_map=((0, 1),), max_routing_swaps=3
    )
    usage = R.estimate_resources(
        [("cx", (0, 2))], n_qubits=3, coupling_map=budget.coupling_map
    )
    violations = R.budget_violations(usage, budget)
    assert usage["routing_feasible"] is False
    assert any("unreachable" in message for message in violations)


def test_topology_aware_cost_penalises_nonlocal_cx():
    direct = R.estimate_resources(
        [("cx", (0, 1))], n_qubits=3, coupling_map=[(0, 1), (1, 2)]
    )
    nonlocal_route = R.estimate_resources(
        [("cx", (0, 2))], n_qubits=3, coupling_map=[(0, 1), (1, 2)]
    )
    assert direct["routed_two_qubit_gate_estimate"] == 1
    assert nonlocal_route["routed_two_qubit_gate_estimate"] == 7


def test_active_subcircuit_compaction_preserves_wire_mapping_and_pass_throughs():
    compact = R.compact_active_subcircuit(
        [("cx", (2, 7)), ("t", (7,))], n_qubits=9
    )
    assert compact["active_subcircuit_width"] == 2
    assert compact["wire_map_original_to_compact"] == {2: 0, 7: 1}
    assert compact["operations"] == [
        {"name": "cx", "targets": [0, 1]},
        {"name": "t", "targets": [1]},
    ]
    assert compact["pass_through_qubits"] == [0, 1, 3, 4, 5, 6, 8]


def test_61_qubit_resource_constrained_ensemble_is_allowed():
    result = E.synthesize_ensemble(
        [("x", (60,)), ("x", (60,))], n_qubits=61,
        time_limit=3, max_depth=1, mutation_count=0,
    )
    assert result["status"] == "proved"
    assert result["num_qubits"] == 61
    assert result["resource_usage"]["allocated_qubits"] == 61


def test_ensemble_enforces_coupling_map_routing_budgets():
    result = E.synthesize_ensemble(
        [("cx", (0, 2))], n_qubits=3, time_limit=3,
        max_depth=1, mutation_count=0,
        resource_budget={
            "max_qubits": 61,
            "coupling_map": [[0, 1], [1, 2]],
            "max_routing_swaps": 2,
            "max_routed_two_qubit_gates": 7,
        },
    )
    assert result["status"] == "proved"
    assert result["resource_usage"]["routing_swap_estimate"] == 2
    assert result["resource_usage"]["routed_two_qubit_gate_estimate"] == 7


def test_routing_cost_is_used_as_candidate_ranking_tiebreaker():
    direct = R.estimate_resources(
        [("cx", (0, 1))], n_qubits=3, coupling_map=[(0, 1), (1, 2)]
    )
    remote = R.estimate_resources(
        [("cx", (0, 2))], n_qubits=3, coupling_map=[(0, 1), (1, 2)]
    )
    assert E._objective_key(direct, "gate_count") < E._objective_key(remote, "gate_count")
