"""Universal Mathematical Structure Discovery: exact and empirical primitives."""

from .invariants import (
    FOUND,
    NO_INVARIANT_IN_BOUNDED_ANSATZ,
    UNRESOLVED_BUDGET,
    InvariantDiscoveryResult,
    PolynomialInvariant,
    PolynomialVectorField,
    UMSDInputError,
    discover_polynomial_invariants,
    verify_polynomial_invariant,
)
from .pde import (
    DifferentialPolynomial,
    PDESystem,
    PDEInputError,
    jet,
    linear_combination,
    partial,
    scalar_field,
)
from .pde_discovery import (
    FIT_NOT_VALIDATED,
    NO_SPARSE_MODEL,
    RECOVERED_ON_HOLDOUT,
    UNRESOLVED_IDENTIFIABILITY,
    UNRESOLVED_NUMERICAL,
    PDEDiscoveryInputError,
    PDEDiscoveryResult,
    DiscoveredPDETerm,
    discover_pde_rhs,
)
from .structure import (
    EQUIVALENT_UNDER_DECLARED_TRANSFORMATIONS,
    FINGERPRINT_COMPLETE,
    NOT_EQUIVALENT_WITHIN_DECLARED_TRANSFORMATIONS,
    PolynomialStructureComparison,
    PolynomialStructureFingerprint,
    StructureInputError,
    canonicalize_polynomial_invariant,
    compare_polynomial_invariants,
)
from .invariant_families import (
    FAMILY_EQUIVALENT,
    FAMILY_FINGERPRINT_COMPLETE,
    FAMILY_NOT_EQUIVALENT,
    UNRESOLVED_FAMILY_BUDGET,
    InvariantFamilyComparison,
    InvariantFamilyFingerprint,
    canonicalize_invariant_family,
    compare_invariant_families,
)
from .system_equivalence import (
    SYSTEM_EQUIVALENT,
    SYSTEM_NOT_EQUIVALENT,
    LinearSystemEquivalenceResult,
    SystemEquivalenceInputError,
    verify_linear_conjugacy,
)

__all__ = [
    "FOUND", "NO_INVARIANT_IN_BOUNDED_ANSATZ", "UNRESOLVED_BUDGET",
    "InvariantDiscoveryResult", "PolynomialInvariant", "PolynomialVectorField",
    "UMSDInputError", "discover_polynomial_invariants", "verify_polynomial_invariant",
    "DifferentialPolynomial", "PDESystem", "PDEInputError", "jet",
    "linear_combination", "partial", "scalar_field",
    "FIT_NOT_VALIDATED", "NO_SPARSE_MODEL", "RECOVERED_ON_HOLDOUT",
    "UNRESOLVED_IDENTIFIABILITY", "UNRESOLVED_NUMERICAL",
    "PDEDiscoveryInputError", "PDEDiscoveryResult", "DiscoveredPDETerm",
    "discover_pde_rhs",
    "EQUIVALENT_UNDER_DECLARED_TRANSFORMATIONS", "FINGERPRINT_COMPLETE",
    "NOT_EQUIVALENT_WITHIN_DECLARED_TRANSFORMATIONS",
    "PolynomialStructureComparison", "PolynomialStructureFingerprint",
    "StructureInputError", "canonicalize_polynomial_invariant",
    "compare_polynomial_invariants",
    "FAMILY_EQUIVALENT", "FAMILY_FINGERPRINT_COMPLETE", "FAMILY_NOT_EQUIVALENT",
    "UNRESOLVED_FAMILY_BUDGET", "InvariantFamilyComparison",
    "InvariantFamilyFingerprint", "canonicalize_invariant_family",
    "compare_invariant_families",
    "SYSTEM_EQUIVALENT", "SYSTEM_NOT_EQUIVALENT",
    "LinearSystemEquivalenceResult", "SystemEquivalenceInputError",
    "verify_linear_conjugacy",
]
