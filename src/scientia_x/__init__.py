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
