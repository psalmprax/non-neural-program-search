"""nnps: domain-adaptable scientific discovery and non-neural program search.

The evaluated program-search components are documented in docs/final_system.md;
the cross-science validation contract is documented in docs/scientific-platform.md.

    from nnps import System, Config, Situation
    sys_ = System(Config())                       # the core configuration
    print(sys_.plan(Situation("chain")).explain())
    result = sys_.self_improve(pool_seed=10)      # the self-improvement loop on the chain language
    model = sys_.sequence_model("text").fit(train_text)      # long-context prediction of a symbol stream (study 18)
    r = synthesize("st", [(["ann.lee@globex.org"], "globex"), ...])  # programming by example (studies 28-29, xe.c)
    r = sys_.solve_deepcoder(seed=3, budget=SearchBudget(max_evaluations=10_000, max_cpu_seconds=1.0))
                                                  # with Config(state_model="hand"): state-aware search (studies 20-22)
    r = synthesize_strings([(["ann.lee@globex.org"], "ann"), ...])  # BUSTLE's string language (study 30, sx.c),
                                                  # with hooks for an outside proposer (op weights, constants, seeds)
    import superopt, cmx                          # 64-bit superoptimizer with Z3 proofs; integer context mixer with
                                                  # per-entity state (src/, see the README)

The chain language needs programs of up to 7 steps, so TN_MAXLEN defaults to 7 here.
"""
import os

os.environ.setdefault("TN_MAXLEN", "7")

from .config import Config, Situation, Plan, plan       # noqa: E402
from .system import System                             # noqa: E402
from .sequence import SequenceModel, plan_sequence     # noqa: E402
from .synth import synthesize                          # noqa: E402
from .search import (SearchBudget, SearchResult, SearchState, StateGuide, SearchEngine,   # noqa: E402
                     LineProblem, LineSearchEngine, ConstantGuide, RelationStateGuide,
                     SearchContractError, FOUND, EXHAUSTED, UNRESOLVED_BUDGET)
from .strings import synthesize_strings                # noqa: E402
from equation_discovery import SparsePolynomialEquationAdapter  # noqa: E402
from dynamics_discovery import PolynomialDynamicsAdapter  # noqa: E402
from reaction_network_discovery import MassActionReactionNetworkAdapter  # noqa: E402
from population_dynamics import GeneralizedLotkaVolterraAdapter  # noqa: E402
from molecular_discovery import MolecularReactionDiscoveryAdapter  # noqa: E402
from materials_discovery import MaterialsStructurePropertyAdapter  # noqa: E402
from spectral_discovery import SpectralFormulaDiscoveryAdapter  # noqa: E402
from reactant_only_mechanism_discovery import ReactantOnlyMechanismDiscoveryAdapter  # noqa: E402
from reaction_pathway_discovery import ReactionPathwayDiscoveryAdapter  # noqa: E402
from molecular_io import (molecule_from_smiles, molecule_from_molblock, molecule_from_sdf,
                          molecule_to_graph, molecule_from_graph, molecule_to_smiles, read_molecule,
                          graph_from_smiles)  # noqa: E402
from spectral_physics import isotope_envelope, score_isotope_envelope  # noqa: E402
from materials_io import read_crystal_text, crystal_to_sample  # noqa: E402
from cid_physics import (fit_cid_energy_calibration, validate_cid_calibration,
                         rrkm_microcanonical_rate, build_cid_channel_from_qm_record,
                         simulate_cid_spectrum)  # noqa: E402
from reaction_energy import (validate_reaction_energy_evidence, validate_reaction_energy_path,
                             run_ase_neb_path, refine_ase_neb_transition_state)  # noqa: E402
from ase_calculations import evaluate_structure_with_ase  # noqa: E402
from scientific_search import (                         # noqa: E402
    ScientificBudget, ScientificCandidate, Adjudication, StageEvidence,
    ScientificDomainAdapter, run_scientific_search, normalised_rmse, pooled_spread,
    term_support, term_support_on_splits,
)
from qec_x import (                                     # noqa: E402
    QECXScientificAdapter, run_qec_discovery, verify_css_code,
    verify_stabilizer_code, five_qubit_perfect_code,
    evaluate_css_iid_noise, evaluate_stabilizer_depolarizing_noise,
)
from qec_x_temporal import (                             # noqa: E402
    QECXTemporalScientificAdapter, subsystem_center_generators,
    build_subsystem_extraction_circuit, build_temporal_detector_error_model,
    decode_temporal_detector_bp_osd, run_subsystem_circuit_monte_carlo,
    subsystem_case_manifest_digest, run_frozen_subsystem_comparison,
    verify_extraction_circuit, subsystem_bare_logical_operators, exact_ml_decoder_table,
)
from qec_x_categorical import exact_categorical_ml_decoder_table  # noqa: E402
from qec_x_advanced import (                             # noqa: E402
    QECXAdvancedScientificAdapter, CircuitNoiseModel,
    make_subsystem_candidate, bacon_shor_subsystem, bacon_shor_3x3,
    propose_bacon_shor_candidates, verify_subsystem_code,
    simulate_circuit_level_noise, decode_css_bp_osd, decode_graphlike_mwpm,
    wilson_interval, run_finite_size_sweep, analyze_finite_size_crossings,
    estimate_hardware_resources,
)

__all__ = ["Config", "Situation", "Plan", "plan", "System", "SearchBudget", "SearchResult", "SearchState", "StateGuide", "SearchEngine",
           "LineProblem", "LineSearchEngine", "ConstantGuide", "RelationStateGuide", "SearchContractError", "FOUND", "EXHAUSTED",
           "UNRESOLVED_BUDGET", "SequenceModel", "plan_sequence", "synthesize", "synthesize_strings", "ScientificBudget", "ScientificCandidate", "Adjudication",
           "StageEvidence", "ScientificDomainAdapter", "run_scientific_search", "normalised_rmse",
           "pooled_spread", "term_support", "term_support_on_splits",
           "SparsePolynomialEquationAdapter", "PolynomialDynamicsAdapter",
           "MassActionReactionNetworkAdapter", "GeneralizedLotkaVolterraAdapter",
           "MolecularReactionDiscoveryAdapter", "MaterialsStructurePropertyAdapter",
           "SpectralFormulaDiscoveryAdapter", "ReactantOnlyMechanismDiscoveryAdapter",
           "ReactionPathwayDiscoveryAdapter", "molecule_from_smiles", "molecule_from_molblock",
           "molecule_from_sdf", "molecule_to_graph", "molecule_from_graph", "molecule_to_smiles",
           "read_molecule", "graph_from_smiles", "isotope_envelope", "score_isotope_envelope",
           "read_crystal_text", "crystal_to_sample", "evaluate_structure_with_ase",
           "validate_reaction_energy_evidence", "validate_reaction_energy_path", "run_ase_neb_path",
           "refine_ase_neb_transition_state", "fit_cid_energy_calibration",
           "validate_cid_calibration", "rrkm_microcanonical_rate",
           "build_cid_channel_from_qm_record", "simulate_cid_spectrum",
           "QECXScientificAdapter", "run_qec_discovery", "verify_css_code",
           "verify_stabilizer_code", "five_qubit_perfect_code",
           "evaluate_css_iid_noise", "evaluate_stabilizer_depolarizing_noise",
           "QECXAdvancedScientificAdapter", "CircuitNoiseModel", "make_subsystem_candidate",
           "bacon_shor_subsystem", "bacon_shor_3x3", "propose_bacon_shor_candidates",
           "verify_subsystem_code", "simulate_circuit_level_noise", "decode_css_bp_osd",
           "decode_graphlike_mwpm", "wilson_interval", "run_finite_size_sweep",
           "analyze_finite_size_crossings", "estimate_hardware_resources",
           "QECXTemporalScientificAdapter", "subsystem_center_generators",
           "build_subsystem_extraction_circuit", "build_temporal_detector_error_model",
           "decode_temporal_detector_bp_osd", "run_subsystem_circuit_monte_carlo",
           "subsystem_case_manifest_digest", "run_frozen_subsystem_comparison",
           "verify_extraction_circuit", "subsystem_bare_logical_operators", "exact_ml_decoder_table",
           "exact_categorical_ml_decoder_table"]
