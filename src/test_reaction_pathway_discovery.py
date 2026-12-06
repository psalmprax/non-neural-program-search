"""Multi-step reaction pathway tests: all spectra are synthetic fixtures."""
from rdkit import Chem
from rdkit.Chem import Descriptors
import scientific_search as S
from molecular_io import molecule_from_smiles
from reaction_pathway_discovery import ReactionPathwayDiscoveryAdapter, _prepare_reactants


def _spectrum():
    molecule=Chem.AddHs(molecule_from_smiles("C=C"))
    mass=Descriptors.ExactMolWt(molecule)+1.007276466621
    return {"peaks":[{"mz":mass,"intensity":100.0}],"charge":1,
            "ion_offset_da":1.007276466621,"tolerance_ppm":5.0,
            "collision_energy_eV":20.0}


def _problem():
    spectrum=_spectrum()
    return {
        "reactant_smiles":"C1CCC1",
        "reaction_conditions":{"temperature_K":500.0,"solvent":"gas phase",
            "source":"synthetic unit test only","allow_ionic_intermediates":False,"allow_proton_transfer":False,
            "allow_radical_intermediates":True},
        "spectrum_train":spectrum,"spectrum_adjudication":spectrum,
        "spectra_stability":[spectrum,spectrum],"spectra_forward":[spectrum],
        "spectra_replication":[spectrum],"min_fragment_recall":0.2,
    }


def test_bounded_multistep_search_generates_products_from_reactants_only():
    adapter=ReactionPathwayDiscoveryAdapter(max_steps=2,max_atoms=20,max_states=3000,
        max_candidates=100,min_fragment_recall=0.2)
    result=S.run_scientific_search(adapter,_problem(),
        budget=S.ScientificBudget(time_limit_seconds=20,max_candidates=100))
    assert result["domain"]=="multi-step-reaction-pathway-discovery"
    assert result["validated_candidates"]
    assert any(len(row["payload"]["steps"])>=2 for row in result["validated_candidates"])
    assert "product_graph" not in _problem()


def test_reaction_conditions_require_provenance():
    problem=_problem()
    problem["reaction_conditions"].pop("source")
    adapter=ReactionPathwayDiscoveryAdapter(max_steps=1,max_states=50)
    try:
        list(adapter.propose(problem,S.ScientificBudget(max_candidates=20)))
    except ValueError as exc:
        assert "provenance" in str(exc)
    else:
        raise AssertionError("missing reaction-condition provenance was accepted")


def test_required_external_qm_evidence_fails_closed_when_missing():
    problem=_problem()
    problem["require_energy_evidence"]=True
    adapter=ReactionPathwayDiscoveryAdapter(max_steps=2,max_states=1000,max_candidates=20)
    result=S.run_scientific_search(adapter,problem,
        budget=S.ScientificBudget(time_limit_seconds=10,max_candidates=20))
    assert result["validated_candidates"]==[]
    assert any(row.get("status")=="unresolved" for row in result["assessments"])


def test_edit_state_search_reports_its_bounds():
    adapter=ReactionPathwayDiscoveryAdapter(max_steps=1,max_states=1,max_candidates=10)
    list(adapter.propose(_problem(),S.ScientificBudget(time_limit_seconds=2,max_candidates=10)))
    assert adapter.last_search_summary["states_examined"]<=1
    assert adapter.last_search_summary["truncated"] is True



def test_reaction_pathway_accepts_mol_sdf_and_graph_native_structures():
    molecule=molecule_from_smiles("C1CCC1")
    molblock=Chem.MolToMolBlock(molecule)
    sdf=molblock+"\n$$$$\n"
    base={"reaction_conditions":{"temperature_K":298.15,"solvent":"water","source":"synthetic parser fixture"}}
    mol_problem={**base,"reactant_structure":{"format":"mol","content":molblock}}
    sdf_problem={**base,"reactant_structure":{"format":"sdf","content":sdf}}
    graph_problem={**base,"reactant_graph":__import__("molecular_io").molecule_to_graph(molecule)}
    for problem in (mol_problem,sdf_problem,graph_problem):
        parsed=_prepare_reactants(problem)
        assert parsed.GetNumAtoms()>=molecule.GetNumAtoms()
        assert all(atom.GetAtomMapNum()>0 for atom in parsed.GetAtoms())
