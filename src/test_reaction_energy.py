"""Strict geometry and Hessian evidence tests for external QM records."""
import pytest
from reaction_energy import (
    validate_reaction_energy_evidence, validate_reaction_energy_path,
    refine_ase_neb_transition_state, run_ase_neb_path,
)


def _geometry():
    return {"symbols":["C","O"],"positions_angstrom":[[0.0,0.0,0.0],[1.3,0.0,0.0]],"atom_map_ids":[1,2]}


def _record(reactant=0.0,ts=1.0,product=-0.2,frequency=-450.0,method="PBE0"):
    return {
        "engine":"ORCA","engine_version":"6.0","method":method,"basis_set":"def2-TZVP",
        "dispersion":"D4","solvent_model":"CPCM","solvent":"water","temperature_K":298.15,
        "charge":0,"multiplicity":1,"energy_kind":"electronic_energy",
        "provenance":"synthetic software test record, not a real calculation",
        "barrier_uncertainty_eV":0.05,
        "reactant":{"energy_eV":reactant,"converged":True,"geometry":_geometry()},
        "transition_state":{"energy_eV":ts,"converged":True,"geometry":_geometry(),
            "max_force_eV_per_angstrom":0.01,"frequencies_cm1":[frequency,120.0,450.0]},
        "product":{"energy_eV":product,"converged":True,"geometry":_geometry()},
    }


def test_external_ts_record_validates_atom_order_barrier_and_hessian():
    result=validate_reaction_energy_evidence(_record())
    assert result["status"]=="VALID"
    assert result["activation_barrier_eV"]==1.0
    assert result["reaction_energy_eV"]==-0.2
    assert result["geometry_atom_order_verified"] is True


def test_two_imaginary_modes_reject_non_transition_state_saddle():
    record=_record()
    record["transition_state"]["frequencies_cm1"]=[-450,-120,450]
    assert validate_reaction_energy_evidence(record)["status"]=="INVALID"


def test_reactant_ts_product_geometry_order_must_match():
    record=_record()
    record["product"]["geometry"]["symbols"]=["O","C"]
    assert validate_reaction_energy_evidence(record)["status"]=="INVALID"


def test_missing_geometry_or_provenance_fails_closed():
    record=_record()
    del record["transition_state"]["geometry"]
    assert validate_reaction_energy_evidence(record)["status"]=="UNRESOLVED"
    record=_record()
    record.pop("provenance")
    assert validate_reaction_energy_evidence(record)["status"]=="UNRESOLVED"


def test_multistep_energy_requires_consistent_settings_and_energy_continuity():
    first=_record()
    second=_record(reactant=-0.2,ts=0.8,product=-0.3)
    second["method"]="B3LYP"
    assert validate_reaction_energy_path([first,second],expected_steps=2)["status"]=="INVALID"
    second=_record(reactant=-0.2,ts=0.8,product=-0.3)
    result=validate_reaction_energy_path([first,second],expected_steps=2)
    assert result["status"]=="VALID"
    assert result["total_reaction_energy_eV"]==pytest.approx(-0.3)



def test_pH_and_catalyst_conditions_must_match_external_energy_provenance():
    record=_record()
    record["reaction_conditions"]={"pH":7.0,"catalysts":["Pt"]}
    assert validate_reaction_energy_evidence(
        record,conditions={"pH":7.0,"catalysts":["Pt"]}
    )["status"]=="VALID"
    assert validate_reaction_energy_evidence(
        record,conditions={"pH":2.0,"catalysts":["Pt"]}
    )["status"]=="INVALID"
    record.pop("reaction_conditions")
    assert validate_reaction_energy_evidence(
        record,conditions={"pH":7.0}
    )["status"]=="UNRESOLVED"



def test_small_negative_numerical_mode_is_not_counted_as_a_second_imaginary_mode():
    record = _record()
    record["transition_state"]["frequencies_cm1"] = [-450.0, -0.5, 120.0, 450.0]
    assert validate_reaction_energy_evidence(record)["status"] == "VALID"


def test_ase_dimer_refinement_and_hessian_certify_a_first_order_saddle():
    pytest.importorskip("ase")
    import numpy as np
    from ase import Atoms
    from ase.calculators.calculator import Calculator, all_changes
    from ase.constraints import FixAtoms

    class DoubleWellCalculator(Calculator):
        implemented_properties = ["energy", "forces"]

        def calculate(self, atoms=None, properties=("energy", "forces"), system_changes=all_changes):
            super().calculate(atoms, properties, system_changes)
            positions = np.asarray(atoms.get_positions(), dtype=float)
            x, y, z = positions[1] - positions[0]
            k, a, b = 5.0, 2.0, 4.0
            # The reaction coordinate is x; y=2 keeps the H-H distance finite
            # throughout IDPP interpolation while x crosses a double well.
            energy = 0.5 * k * ((y-2.0)**2 + z*z) - 0.5 * a * x*x + 0.25 * b * x**4
            gradient = np.asarray([-a*x + b*x**3, k*(y-2.0), k*z])
            forces = np.zeros_like(positions)
            forces[1] = -gradient
            forces[0] = gradient
            self.results = {"energy": float(energy), "forces": forces}

    def image(z):
        atoms = Atoms("H2", positions=[[0, 0, 0], [z, 2.0, 0]])
        atoms.set_constraint(FixAtoms(indices=[0]))
        return atoms

    provenance = {
        "engine": "SyntheticDoubleWell", "engine_version": "1.0",
        "method": "analytic-test-potential", "basis_set": "not-applicable",
        "dispersion": "none", "solvent_model": "gas-phase",
        "solvent": "gas", "temperature_K": 298.15, "charge": 0,
        "multiplicity": 1, "energy_kind": "electronic_energy",
        "electronic_converged": True,
        "provenance": "synthetic software test potential; not a scientific result",
    }
    result = run_ase_neb_path(
        [image(-0.7), image(0.06), image(0.7)], DoubleWellCalculator,
        fmax=0.03, max_steps=250, certify_transition_state=True,
        transition_state_provenance=provenance,
        transition_state_fmax=0.03, transition_state_max_steps=250,
        vibration_delta_angstrom=0.005, imaginary_frequency_threshold_cm1=20.0,
        min_reaction_mode_overlap=0.5,
    )
    assert result["transition_state_verified"] is True, result.get("transition_state_evidence")
    assert result["transition_state_evidence"]["status"] == "VALID"
    assert result["transition_state_energy_record"]["reactant"]["frequencies_cm1"]
    assert result["transition_state_energy_record"]["product"]["frequencies_cm1"]
    assert result["transition_state_refinement"]["imaginary_mode_count"] == 1
    assert result["transition_state_refinement"]["imaginary_mode_neb_overlap"] >= 0.5
    assert result["transition_state_refinement"]["max_force_eV_per_angstrom"] <= 0.03
