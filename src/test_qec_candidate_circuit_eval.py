from __future__ import annotations

from constructive_qec_general import (
    puncture_css_subsystem,
    rotated_toric_4x4_reference,
)
from qec_candidate_circuit_eval import css_masks_to_gauge_generators
from qec_x_temporal import build_subsystem_extraction_circuit


def test_punctured_css_candidate_enters_common_temporal_extraction_pipeline():
    gx, gz, n = rotated_toric_4x4_reference()
    child = puncture_css_subsystem(gx, gz, n, qubit=0)
    generators, certificate = css_masks_to_gauge_generators(
        child["gx_rows"], child["gz_rows"], child["n"]
    )

    assert (certificate["n"], certificate["k"]) == (15, 3)
    assert (certificate["d_x"], certificate["d_z"]) == (3, 3)
    assert len(generators) == 12

    extraction = build_subsystem_extraction_circuit(
        generators, n_data_qubits=15, rounds=2
    )
    assert extraction["validity"]["status"] == "VALID"
    assert extraction["validity"]["measurements_checked"] == 24
    assert extraction["n_ancilla_qubits"] == 12
    assert extraction["logical_operators"]
