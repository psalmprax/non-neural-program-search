"""SCIENTIA-X: independent tools for competing scientific hypotheses."""

from .core import (
    DuplicateObservationError,
    EvidenceLedger,
    Experiment,
    ExperimentScore,
    Hypothesis,
    HypothesisArchive,
    InconsistentObservationError,
    LedgerConflictError,
    LedgerEvent,
    LedgerIntegrityError,
    PosteriorSnapshot,
    ScientiaXError,
)

__all__ = [
    "DuplicateObservationError",
    "EvidenceLedger",
    "Experiment",
    "ExperimentScore",
    "Hypothesis",
    "HypothesisArchive",
    "InconsistentObservationError",
    "LedgerConflictError",
    "LedgerEvent",
    "LedgerIntegrityError",
    "PosteriorSnapshot",
    "ScientiaXError",
]

from .uncertainty import (
    DirichletCategoricalLikelihood,
    UncertainCategoricalExperiment,
    score_uncertain_experiments,
)

from .lineage import (
    EquivalenceClaim,
    HypothesisLineage,
    LineageError,
    TransformationRecord,
)

__all__.extend([
    "EquivalenceClaim",
    "HypothesisLineage",
    "LineageError",
    "TransformationRecord",
])

from .proposers import (
    DiscoveryProblem,
    DiscoveryProposer,
    EvolutionaryProgramProposer,
    EvolutionaryProposalStep,
    EvolutionarySearchCheckpoint,
    EVOLUTIONARY_CHECKPOINT_SCHEMA_VERSION,
    EVOLUTIONARY_RNG_ID,
    ExhaustiveExpressionProposer,
    ExpressionCandidate,
    PROPOSER_API_VERSION,
    ProposalBatch,
    ProposerContractError,
    RandomProgramProposer,
    WORK_UNIT_MODEL,
    evaluate_expression,
    expression_complexity,
    expression_text,
)
from .residual import ResidualExpressionProposer
from .proposer_benchmark import (
    PROTOCOL_ID as PROPOSER_BENCHMARK_PROTOCOL_ID,
    run_proposer_benchmark,
)

__all__.extend([
    "DiscoveryProblem",
    "DiscoveryProposer",
    "EvolutionaryProgramProposer",
    "EvolutionaryProposalStep",
    "EvolutionarySearchCheckpoint",
    "EVOLUTIONARY_CHECKPOINT_SCHEMA_VERSION",
    "EVOLUTIONARY_RNG_ID",
    "ExhaustiveExpressionProposer",
    "ExpressionCandidate",
    "PROPOSER_API_VERSION",
    "ProposalBatch",
    "ProposerContractError",
    "RandomProgramProposer",
    "ResidualExpressionProposer",
    "WORK_UNIT_MODEL",
    "evaluate_expression",
    "expression_complexity",
    "expression_text",
    "PROPOSER_BENCHMARK_PROTOCOL_ID",
    "run_proposer_benchmark",
])

from .verification import (
    PolynomialCheck,
    PolynomialVerificationError,
    VerificationReceipt,
    load_equivalence_verification_receipts,
    verify_and_record_equivalence_claim,
    verify_polynomial_equivalence,
)

__all__.extend([
    "PolynomialCheck",
    "PolynomialVerificationError",
    "VerificationReceipt",
    "load_equivalence_verification_receipts",
    "verify_and_record_equivalence_claim",
    "verify_polynomial_equivalence",
])

from .memory import (
    ArchivedProposalBatch,
    AllocationDecisionRecord,
    CandidateOccurrence,
    CandidateValidation,
    ProposalMemory,
    ProposalMemoryError,
)

__all__.extend([
    "ArchivedProposalBatch",
    "AllocationDecisionRecord",
    "CandidateOccurrence",
    "CandidateValidation",
    "ProposalMemory",
    "ProposalMemoryError",
])

from .allocation import (
    ALLOCATION_POLICY_ID,
    AdaptiveComputeAllocator,
    AllocationDecision,
    AllocationError,
    MemoryLearningReport,
    ProposerPosterior,
)
from .allocation_benchmark import (
    ALLOCATION_BENCHMARK_PROTOCOL_ID,
    run_compute_allocation_benchmark,
)

__all__.extend([
    "ALLOCATION_POLICY_ID",
    "AdaptiveComputeAllocator",
    "AllocationDecision",
    "AllocationError",
    "MemoryLearningReport",
    "ProposerPosterior",
    "ALLOCATION_BENCHMARK_PROTOCOL_ID",
    "run_compute_allocation_benchmark",
])

from .real_allocation_benchmark import (
    REAL_ALLOCATION_BENCHMARK_PROTOCOL_ID,
    run_real_proposer_allocation_benchmark,
)

__all__.extend([
    "REAL_ALLOCATION_BENCHMARK_PROTOCOL_ID",
    "run_real_proposer_allocation_benchmark",
])

from .evolutionary_checkpoint_benchmark import (
    EVOLUTIONARY_CHECKPOINT_BENCHMARK_PROTOCOL_ID,
    run_evolutionary_checkpoint_benchmark,
)

__all__.extend([
    "EVOLUTIONARY_CHECKPOINT_BENCHMARK_PROTOCOL_ID",
    "run_evolutionary_checkpoint_benchmark",
])

from .continuous import (
    CONTINUOUS_MODEL_ID,
    CONTINUOUS_SCHEMA_VERSION,
    CONTINUOUS_REJUVENATION_EVENT,
    ContinuousExperiment,
    ContinuousExperimentScore,
    ContinuousInferenceArchive,
    ContinuousInferenceError,
    ContinuousMeasurement,
    ContinuousPosteriorSnapshot,
    CorrelatedGaussianParameterBelief,
    DuplicateContinuousObservationError,
    ExactContinuousMeasurement,
    IntervalCensoredMeasurement,
    ParticleRejuvenationDiagnostics,
    ParticleRejuvenationResult,
    run_continuous_censored_benchmark,
    run_particle_rejuvenation_benchmark,
    score_continuous_experiments,
)

__all__.extend([
    "CONTINUOUS_MODEL_ID",
    "CONTINUOUS_SCHEMA_VERSION",
    "CONTINUOUS_REJUVENATION_EVENT",
    "ContinuousExperiment",
    "ContinuousExperimentScore",
    "ContinuousInferenceArchive",
    "ContinuousInferenceError",
    "ContinuousMeasurement",
    "ContinuousPosteriorSnapshot",
    "CorrelatedGaussianParameterBelief",
    "DuplicateContinuousObservationError",
    "ExactContinuousMeasurement",
    "IntervalCensoredMeasurement",
    "ParticleRejuvenationDiagnostics",
    "ParticleRejuvenationResult",
    "run_continuous_censored_benchmark",
    "run_particle_rejuvenation_benchmark",
    "score_continuous_experiments",
])

from .discovery import DiscoveryResult, Observation, PolynomialDiscovery

__all__.extend(["DiscoveryResult", "Observation", "PolynomialDiscovery"])

from .portfolio import DiscoveryBudget, DiscoveryPortfolio, PortfolioResult, ProbePolicy

__all__.extend(["DiscoveryBudget", "DiscoveryPortfolio", "PortfolioResult", "ProbePolicy"])

from .operation_memory import OperationMemory
from .residual_adapter import ResidualEngine, ResidualReceipt
from .strategy_history import AcquisitionHistory
from .validation import SealedHoldout, ValidationReceipt

__all__.extend(["OperationMemory", "ResidualEngine", "ResidualReceipt",
                "AcquisitionHistory", "SealedHoldout", "ValidationReceipt"])

from .api import Evidence, Report, STRATEGIES, StrategyRegistry, discover, replay
from .science import ScienceOptions, fit_science, prepare_science

__all__.extend(["Evidence", "Report", "STRATEGIES", "StrategyRegistry", "discover",
                "replay", "ScienceOptions", "fit_science", "prepare_science"])
