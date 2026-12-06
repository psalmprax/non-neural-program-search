"""Loss-aware molecular structure I/O using RDKit when installed.

Preserves isotope labels, formal charge, radical electrons, aromaticity,
stereochemistry, atom maps and explicit/implicit hydrogen metadata.
"""
from __future__ import annotations

from io import BytesIO
from typing import Any, Mapping


def _rdkit():
    try:
        from rdkit import Chem
        from rdkit.Chem import rdMolDescriptors
    except ImportError as exc:
        raise RuntimeError("molecular structure parsing requires the chemistry extra (RDKit)") from exc
    return Chem, rdMolDescriptors


def molecule_from_smiles(smiles: str, *, add_hydrogens: bool = False):
    Chem, _ = _rdkit()
    if not isinstance(smiles, str) or not smiles.strip():
        raise ValueError("SMILES must be a non-empty string")
    molecule = Chem.MolFromSmiles(smiles, sanitize=True)
    if molecule is None:
        raise ValueError("RDKit could not parse/sanitize the supplied SMILES")
    Chem.AssignStereochemistry(molecule, cleanIt=True, force=True)
    return Chem.AddHs(molecule) if add_hydrogens else molecule


def molecule_from_molblock(block: str, *, sanitize: bool = True, remove_hydrogens: bool = False):
    Chem, _ = _rdkit()
    if not isinstance(block, str) or not block.strip():
        raise ValueError("MOL block must be a non-empty string")
    molecule = Chem.MolFromMolBlock(block, sanitize=sanitize, removeHs=remove_hydrogens, strictParsing=True)
    if molecule is None:
        raise ValueError("RDKit could not parse/sanitize the MOL block")
    Chem.AssignStereochemistry(molecule, cleanIt=True, force=True)
    return molecule


def molecule_from_sdf(sdf_text: str, *, remove_hydrogens: bool = False) -> list[Any]:
    Chem, _ = _rdkit()
    if not isinstance(sdf_text, str) or not sdf_text.strip():
        raise ValueError("SDF text must be non-empty")
    supplier = Chem.ForwardSDMolSupplier(
        BytesIO(sdf_text.encode("utf-8")), sanitize=True, removeHs=remove_hydrogens, strictParsing=True
    )
    molecules = [molecule for molecule in supplier if molecule is not None]
    if not molecules:
        raise ValueError("SDF contained no valid molecules")
    for molecule in molecules:
        Chem.AssignStereochemistry(molecule, cleanIt=True, force=True)
    return molecules


def molecule_to_smiles(molecule, *, canonical: bool = True, isomeric: bool = True) -> str:
    Chem, _ = _rdkit()
    if molecule is None:
        raise ValueError("molecule cannot be None")
    return Chem.MolToSmiles(Chem.Mol(molecule), canonical=canonical, isomericSmiles=isomeric)


def molecule_to_graph(molecule, *, include_hydrogens: bool = True) -> dict[str, Any]:
    Chem, rdMolDescriptors = _rdkit()
    if molecule is None:
        raise ValueError("molecule cannot be None")
    mol = Chem.Mol(molecule)
    if include_hydrogens:
        mol = Chem.AddHs(mol, addCoords=mol.GetNumConformers() > 0)
    Chem.AssignStereochemistry(mol, cleanIt=True, force=True)
    conformer = mol.GetConformer() if mol.GetNumConformers() else None
    atoms = []
    for atom in mol.GetAtoms():
        atoms.append({
            "id": int(atom.GetIdx()), "element": atom.GetSymbol(),
            "isotope": int(atom.GetIsotope()) or None,
            "formal_charge": int(atom.GetFormalCharge()),
            "radical_electrons": int(atom.GetNumRadicalElectrons()),
            "aromatic": bool(atom.GetIsAromatic()),
            "chiral_tag": str(atom.GetChiralTag()),
            "cip_code": atom.GetProp("_CIPCode") if atom.HasProp("_CIPCode") else None,
            "atom_map": int(atom.GetAtomMapNum()) or None,
            "explicit_hydrogens": int(atom.GetNumExplicitHs()),
            "implicit_hydrogens": int(atom.GetNumImplicitHs()),
            "total_hydrogens": int(atom.GetTotalNumHs(includeNeighbors=True)),
            "no_implicit": bool(atom.GetNoImplicit()),
            "coordinates_angstrom": (None if conformer is None else [
                float(conformer.GetAtomPosition(atom.GetIdx()).x),
                float(conformer.GetAtomPosition(atom.GetIdx()).y),
                float(conformer.GetAtomPosition(atom.GetIdx()).z),
            ]),
        })
    bonds = []
    for bond in mol.GetBonds():
        order = 1.5 if bond.GetIsAromatic() else float(bond.GetBondTypeAsDouble())
        bonds.append({
            "a": int(bond.GetBeginAtomIdx()), "b": int(bond.GetEndAtomIdx()),
            "order": order, "aromatic": bool(bond.GetIsAromatic()),
            "stereo": str(bond.GetStereo()),
            "stereo_atoms": [int(value) for value in bond.GetStereoAtoms()],
            "direction": str(bond.GetBondDir()),
        })
    return {
        "atoms": atoms, "bonds": bonds,
        "canonical_smiles": Chem.MolToSmiles(mol, canonical=True, isomericSmiles=True),
        "molecular_formula": rdMolDescriptors.CalcMolFormula(mol),
        "total_formal_charge": sum(atom["formal_charge"] for atom in atoms),
        "atom_count": len(atoms), "bond_count": len(bonds),
        "aromatic_atom_count": sum(atom["aromatic"] for atom in atoms),
        "stereocentre_count": sum(bool(atom.GetChiralTag() != Chem.ChiralType.CHI_UNSPECIFIED) for atom in mol.GetAtoms()),
    }


def graph_from_smiles(smiles: str, *, add_hydrogens: bool = True) -> dict[str, Any]:
    return molecule_to_graph(molecule_from_smiles(smiles), include_hydrogens=add_hydrogens)


def molecule_from_graph(graph: Mapping[str, Any], *, sanitize: bool = True):
    Chem, _ = _rdkit()
    if not isinstance(graph, Mapping) or not isinstance(graph.get("atoms"), list):
        raise ValueError("graph must contain an atoms list")
    editable = Chem.RWMol()
    for row in graph["atoms"]:
        atom = Chem.Atom(str(row["element"]))
        atom.SetIsotope(int(row.get("isotope") or 0))
        atom.SetFormalCharge(int(row.get("formal_charge", 0)))
        atom.SetNumRadicalElectrons(int(row.get("radical_electrons", 0)))
        atom.SetIsAromatic(bool(row.get("aromatic", False)))
        if row.get("atom_map") is not None:
            atom.SetAtomMapNum(int(row["atom_map"]))
        atom.SetNumExplicitHs(int(row.get("explicit_hydrogens", 0)))
        atom.SetNoImplicit(bool(row.get("no_implicit", False)))
        chiral = str(row.get("chiral_tag", "CHI_UNSPECIFIED")).split(".")[-1]
        if hasattr(Chem.ChiralType, chiral):
            atom.SetChiralTag(getattr(Chem.ChiralType, chiral))
        editable.AddAtom(atom)
    for row in graph.get("bonds", []):
        left, right = int(row["a"]), int(row["b"])
        order = float(row.get("order", 1.0))
        aromatic = bool(row.get("aromatic", False)) or abs(order - 1.5) < 1e-8
        if aromatic:
            kind = Chem.BondType.AROMATIC
        elif order == 1:
            kind = Chem.BondType.SINGLE
        elif order == 2:
            kind = Chem.BondType.DOUBLE
        elif order == 3:
            kind = Chem.BondType.TRIPLE
        else:
            raise ValueError("unsupported bond order in molecular graph")
        editable.AddBond(left, right, kind)
        bond = editable.GetBondBetweenAtoms(left, right)
        if aromatic:
            bond.SetIsAromatic(True)
            editable.GetAtomWithIdx(left).SetIsAromatic(True)
            editable.GetAtomWithIdx(right).SetIsAromatic(True)
        direction = str(row.get("direction", "NONE")).split(".")[-1]
        if hasattr(Chem.BondDir, direction):
            bond.SetBondDir(getattr(Chem.BondDir, direction))
        stereo = str(row.get("stereo", "STEREONONE")).split(".")[-1]
        if hasattr(Chem.BondStereo, stereo):
            bond.SetStereo(getattr(Chem.BondStereo, stereo))
        stereo_atoms = row.get("stereo_atoms") or []
        if len(stereo_atoms) == 2:
            bond.SetStereoAtoms(int(stereo_atoms[0]), int(stereo_atoms[1]))
    molecule = editable.GetMol()
    coordinate_rows = [row.get("coordinates_angstrom") for row in graph["atoms"]]
    if any(row is not None for row in coordinate_rows):
        if any(row is None or len(row) != 3 for row in coordinate_rows):
            raise ValueError("coordinates_angstrom must be supplied for every atom or none")
        conformer = Chem.Conformer(len(coordinate_rows))
        for index, row in enumerate(coordinate_rows):
            values = [float(value) for value in row]
            if not all(__import__("math").isfinite(value) for value in values):
                raise ValueError("coordinates_angstrom must be finite")
            conformer.SetAtomPosition(index, values)
        conformer.Set3D(True)
        molecule.AddConformer(conformer, assignId=True)
    if sanitize:
        try:
            Chem.SanitizeMol(molecule)
            Chem.AssignStereochemistry(molecule, cleanIt=True, force=True)
        except Exception as exc:
            raise ValueError(f"molecular graph failed RDKit sanitization: {exc}") from exc
    return molecule


def read_molecule(source: str, *, format: str, add_hydrogens: bool = False):
    fmt = str(format).strip().lower()
    if fmt in {"smiles", "smi"}:
        return molecule_from_smiles(source, add_hydrogens=add_hydrogens)
    if fmt in {"mol", "molblock", "mdl"}:
        molecule = molecule_from_molblock(source)
        if add_hydrogens:
            Chem, _ = _rdkit()
            molecule = Chem.AddHs(molecule)
        return molecule
    if fmt in {"sdf", "sd"}:
        molecules = molecule_from_sdf(source)
        if add_hydrogens:
            Chem, _ = _rdkit()
            molecules = [Chem.AddHs(molecule) for molecule in molecules]
        return molecules
    raise ValueError("format must be one of smiles, mol, or sdf")
