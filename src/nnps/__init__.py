"""nnps: domain-adaptable scientific discovery and non-neural program search.

The evaluated program-search components are documented in docs/final_system.md;
the cross-science validation contract is documented in docs/scientific-platform.md.

    from nnps import System, Config, Situation
    sys_ = System(Config())                       # the core configuration
    print(sys_.plan(Situation("chain")).explain())
    result = sys_.self_improve(pool_seed=10)      # the self-improvement loop on the chain language
    model = sys_.sequence_model("text").fit(train_text)      # long-context prediction of a symbol stream (study 18)
    r = synthesize("st", [(["ann.lee@globex.org"], "globex"), ...])  # programming by example (studies 28-29, xe.c)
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
from .strings import synthesize_strings                # noqa: E402
from equation_discovery import SparsePolynomialEquationAdapter  # noqa: E402
from dynamics_discovery import PolynomialDynamicsAdapter  # noqa: E402
from reaction_network_discovery import MassActionReactionNetworkAdapter  # noqa: E402
from population_dynamics import GeneralizedLotkaVolterraAdapter  # noqa: E402
from molecular_discovery import MolecularReactionDiscoveryAdapter  # noqa: E402
from materials_discovery import MaterialsStructurePropertyAdapter  # noqa: E402
from spectral_discovery import SpectralFormulaDiscoveryAdapter  # noqa: E402
from reactant_only_mechanism_discovery import ReactantOnlyMechanismDiscoveryAdapter  # noqa: E402
from scientific_search import (                         # noqa: E402
    ScientificBudget, ScientificCandidate, Adjudication, StageEvidence,
    ScientificDomainAdapter, run_scientific_search,
)

__all__ = ["Config", "Situation", "Plan", "plan", "System", "SequenceModel", "plan_sequence", "synthesize", "synthesize_strings", "ScientificBudget", "ScientificCandidate", "Adjudication",
           "StageEvidence", "ScientificDomainAdapter", "run_scientific_search",
           "SparsePolynomialEquationAdapter", "PolynomialDynamicsAdapter",
           "MassActionReactionNetworkAdapter", "GeneralizedLotkaVolterraAdapter",
           "MolecularReactionDiscoveryAdapter", "MaterialsStructurePropertyAdapter",
           "SpectralFormulaDiscoveryAdapter", "ReactantOnlyMechanismDiscoveryAdapter"]
