"""Strict geometry and Hessian evidence tests for external QM records."""
import pytest
from reaction_energy import validate_reaction_energy_evidence,validate_reaction_energy_path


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
