"""Common temporal circuit evaluation adapter for CSS QEC candidates.

The adapter converts independently represented GF(2) CSS row spaces into +1
Pauli gauge generators, checks them with the QEC-X symplectic referee, compiles
the same repeated-round extraction model, and runs its circuit-level Pauli
simulator. It deliberately reports UNRESOLVED rather than ranking candidates
when either algebra referee or the circuit pipeline cannot complete.
"""
from __future__ import annotations

from collections.abc import Sequence

from constructive_qec_general import verify_css_subsystem
from qec_x_advanced import (
    CircuitNoiseModel,
    make_subsystem_candidate,
    verify_subsystem_code,
)
from qec_x_temporal import (
    build_subsystem_extraction_circuit,
    run_subsystem_circuit_monte_carlo,
)


def css_masks_to_gauge_generators(
    gx_rows: Sequence[int],
    gz_rows: Sequence[int],
    n: int,
) -> tuple[tuple[str, ...], dict]:
    """Convert CSS X/Z row masks into canonical +1 Pauli gauge generators."""
    certificate = verify_css_subsystem(gx_rows, gz_rows, n, compute_distances=True)
    generators = []
    for axis, rows in (
        ("X", certificate["gauge_x_basis"]),
        ("Z", certificate["gauge_z_basis"]),
    ):
        for row in rows:
            generators.append("".join(
                axis if (int(row) >> qubit) & 1 else "I"
                for qubit in range(n)
            ))
    if not generators:
        raise ValueError("CSS candidate has no nontrivial gauge generators")
    return tuple(generators), certificate


def evaluate_css_candidate_circuit(
    gx_rows: Sequence[int],
    gz_rows: Sequence[int],
    n: int,
    *,
    noise: CircuitNoiseModel,
    rounds: int = 2,
    shots: int = 1000,
    seed: int = 0,
    decoder: str = "BP_OSD",
    max_states: int = 2_000_000,
    verification_time_limit: float = 10.0,
    max_fault_events: int = 20_000,
    flag_mode: str = "none",
    final_readout_mode: str = "ideal_stabilizer",
) -> dict:
    """Independently verify and circuit-simulate a CSS subsystem candidate.

    The extraction compiler measures the derived CSS stabilizer centre in
    separate X and Z blocks. The default uses an ideal final stabilizer readout;
    noisy_stabilizer_round appends one additional complete noisy stabilizer
    round instead. This is not direct data-qubit readout and is not a threshold
    calculation.
    """
    if not isinstance(noise, CircuitNoiseModel):
        raise TypeError("noise must be a CircuitNoiseModel")
    generators, algebra = css_masks_to_gauge_generators(gx_rows, gz_rows, n)
    candidate = make_subsystem_candidate(
        generators,
        n_qubits=n,
        family="CSS candidate from general construction calculus",
        description="CSS row-space candidate independently checked before temporal evaluation",
        metadata={
            "n": algebra["n"],
            "k": algebra["k"],
            "gauge_qubits": algebra["gauge_qubits"],
            "d_x": algebra["d_x"],
            "d_z": algebra["d_z"],
            "algebra_method": "GF(2) gauge-centre nullspaces and exhaustive pure-axis distance",
        },
    )

    referee = verify_subsystem_code(
        generators,
        n_qubits=n,
        max_states=max_states,
        time_limit_seconds=verification_time_limit,
    )
    if referee.get("status") != "VALID":
        return {
            "status": "UNRESOLVED" if referee.get("status") == "UNRESOLVED" else "INVALID",
            "reason": "independent symplectic referee did not return VALID",
            "algebra_certificate": algebra,
            "independent_referee": referee,
        }

    referee_code = referee.get("code", {})
    expected = (algebra["n"], algebra["k"], algebra["gauge_qubits"], algebra["distance"])
    actual = (
        referee_code.get("n"),
        referee_code.get("k"),
        referee_code.get("gauge_qubits"),
        referee_code.get("dressed_distance"),
    )
    if expected != actual:
        return {
            "status": "REFEREE_DISAGREEMENT",
            "reason": "independent symplectic referee disagrees with the GF(2) subsystem certificate",
            "expected": expected,
            "actual": actual,
            "algebra_certificate": algebra,
            "independent_referee": referee,
        }

    extraction = build_subsystem_extraction_circuit(
        generators, n_data_qubits=n, rounds=rounds, flag_mode=flag_mode,
        final_readout_mode=final_readout_mode,
    )
    if extraction.get("validity", {}).get("status") != "VALID":
        return {
            "status": "INVALID",
            "reason": "temporal extraction circuit failed its operator-pullback verification",
            "algebra_certificate": algebra,
            "independent_referee": referee,
            "extraction_validity": extraction.get("validity"),
        }

    simulation = run_subsystem_circuit_monte_carlo(
        candidate,
        rounds=rounds,
        shots=shots,
        noise=noise,
        seed=seed,
        decoder=decoder,
        max_fault_events=max_fault_events,
        flag_mode=flag_mode,
        final_readout_mode=final_readout_mode,
    )
    if simulation.get("status") != "COMPLETED":
        return {
            "status": "UNRESOLVED",
            "reason": simulation.get("reason", "temporal circuit simulation did not complete"),
            "algebra_certificate": algebra,
            "independent_referee": referee,
            "extraction_validity": extraction["validity"],
            "simulation": simulation,
        }

    single_fault_audit = simulation["detector_error_model"]["single_fault_audit"]
    nonzero_fault_events = simulation["detector_error_model"]["fault_variables"]
    single_fault_tolerant = (
        nonzero_fault_events > 0
        and single_fault_audit["undetected_logical_single_faults"] == 0
        and single_fault_audit["ambiguous_single_faults"] == 0
        and single_fault_audit["first_order_failure_floor"] <= 1e-15
    )
    if nonzero_fault_events == 0:
        single_fault_status = "NOT_ASSESSED_NO_NONZERO_FAULT_EVENTS"
    elif single_fault_tolerant:
        single_fault_status = "SINGLE_FAULT_TOLERANT_UNDER_TESTED_MODEL"
    else:
        single_fault_status = "NOT_SINGLE_FAULT_TOLERANT"
    return {
        "status": "CIRCUIT_EVALUATED",
        "single_fault_status": single_fault_status,
        "candidate_id": candidate["candidate_id"],
        "code": {
            "n": algebra["n"],
            "k": algebra["k"],
            "gauge_qubits": algebra["gauge_qubits"],
            "d_x": algebra["d_x"],
            "d_z": algebra["d_z"],
            "distance": algebra["distance"],
        },
        "generator_count": len(generators),
        "algebra_certificate": algebra,
        "independent_referee": referee,
        "extraction_validity": extraction["validity"],
        "simulation": simulation,
        "single_fault_audit": single_fault_audit,
        "interpretation_boundary": [
            "The independent QEC-X symplectic referee must agree with the GF(2) certificate.",
            "The extraction compiler verifies the stabilizer measurements by operator pullback.",
            (
                "The finite-shot simulator uses an ideal final stabilizer readout."
                if final_readout_mode == "ideal_stabilizer"
                else "The finite-shot simulator appends an additional noisy stabilizer round; it does not perform direct data-qubit readout."
            ),
            "This result is not an asymptotic threshold, hardware result, novelty certificate, or automatic superiority verdict.",
            "The BP_OSD decoder uses the merged independent-event approximation; mutually exclusive per-location categorical alternatives are not treated exactly in this mode.",
            "SINGLE_FAULT_TOLERANT_UNDER_TESTED_MODEL is only a finite model-specific single-fault audit result, not a general distance-t proof.",
        ],
    }


__all__ = ["css_masks_to_gauge_generators", "evaluate_css_candidate_circuit"]
