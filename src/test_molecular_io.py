import pytest
from rdkit import Chem
from rdkit.Chem import AllChem
from molecular_io import (
    graph_from_smiles,molecule_from_graph,molecule_from_molblock,molecule_from_sdf,
    molecule_from_smiles,molecule_to_graph,molecule_to_smiles,
)


def test_smiles_roundtrip_preserves_isotopes_aromaticity_and_chirality():
    smiles="[13CH3][C@H](O)c1ccccc1"
    molecule=molecule_from_smiles(smiles)
    graph=molecule_to_graph(molecule,include_hydrogens=False)
    assert graph["aromatic_atom_count"]==6
    assert graph["stereocentre_count"]==1
    assert any(atom["isotope"]==13 for atom in graph["atoms"])
    restored=molecule_from_smiles(molecule_to_smiles(molecule))
    assert Chem.MolToSmiles(restored,isomericSmiles=True)==Chem.MolToSmiles(molecule,isomericSmiles=True)


def test_explicit_hydrogens_and_stereochemistry_survive_graph_roundtrip():
    graph=graph_from_smiles("C[C@H](O)F",add_hydrogens=True)
    assert sum(row["element"]=="H" for row in graph["atoms"])==5
    restored=molecule_from_graph(graph)
    assert Chem.MolToSmiles(restored,isomericSmiles=True)==graph["canonical_smiles"]


def test_mol_and_sdf_readers_parse_multiple_structures():
    molecule=molecule_from_smiles("C[C@H](O)F")
    block=Chem.MolToMolBlock(molecule)
    parsed=molecule_from_molblock(block)
    assert Chem.MolToSmiles(parsed,isomericSmiles=True)==Chem.MolToSmiles(molecule,isomericSmiles=True)
    sdf=block+"\\n$$$$\\n"+Chem.MolToMolBlock(molecule_from_smiles("c1ccccc1"))+"\\n$$$$\\n"
    assert len(molecule_from_sdf(sdf))==2



def test_three_dimensional_coordinates_survive_graph_conversion():
    molecule=Chem.AddHs(molecule_from_smiles("CCO"))
    assert AllChem.EmbedMolecule(molecule,randomSeed=17)==0
    graph=molecule_to_graph(molecule,include_hydrogens=False)
    assert all(row["coordinates_angstrom"] is not None for row in graph["atoms"])
    restored=molecule_from_graph(graph)
    assert restored.GetNumConformers()==1
    for index,row in enumerate(graph["atoms"]):
        position=restored.GetConformer().GetAtomPosition(index)
        assert [position.x,position.y,position.z]==pytest.approx(row["coordinates_angstrom"])
