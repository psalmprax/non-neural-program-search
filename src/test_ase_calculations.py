import pytest
ase=pytest.importorskip("ase")
from ase import Atoms
from ase.build import bulk
from ase.calculators.emt import EMT
from ase_calculations import evaluate_structure_with_ase


def test_calculator_bridge_records_units_convergence_and_provenance():
    atoms=bulk("Cu","fcc",a=3.6,cubic=True)
    record=evaluate_structure_with_ase(atoms,EMT(),provenance={
        "engine":"ASE-EMT","engine_version":ase.__version__,"method":"EMT",
        "parameters":{"model":"ASE EMT"},"source":"deterministic unit test fixture"},
        electronic_converged=True)
    assert record["units"]["energy"]=="eV"
    assert record["units"]["stress"]=="GPa"
    assert record["electronic_converged"] is True
    assert len(record["forces_eV_per_angstrom"])==len(atoms)
    assert record["energy_per_atom_eV"]==pytest.approx(record["energy_eV"]/len(atoms))


def test_calculator_bridge_requires_provenance():
    atoms=Atoms("Cu",positions=[[0,0,0]],cell=[3,3,3],pbc=True)
    with pytest.raises(ValueError,match="provenance"):
        evaluate_structure_with_ase(atoms,EMT(),provenance={},electronic_converged=True)
